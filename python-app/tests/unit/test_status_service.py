import threading

from sportsneurd.status import Outcome, Progress, RunType, StatusService


def test_idle_service_reports_port_and_no_runs() -> None:
    service = StatusService(port=8287)

    body = service.snapshot().to_dict()
    assert body["port"] == 8287
    assert body["runs"] == []


def test_process_start_time_is_reported_and_does_not_change() -> None:
    service = StatusService(port=8287)

    first = service.snapshot().to_dict()["startedAtMillis"]
    service.start_run(RunType.DOWNLOAD, "NBA", "run-1")
    second = service.snapshot().to_dict()["startedAtMillis"]

    assert isinstance(first, int)
    assert first == second


def test_running_run_reports_type_sport_activity_and_progress() -> None:
    service = StatusService(port=8287)

    service.start_run(RunType.BATCH_TRAINING, "NCAABB", "corr-1")
    service.set_activity("corr-1", "training", Progress(current=2, total=5))
    body = service.snapshot().to_dict()

    assert body["port"] == 8287
    assert len(body["runs"]) == 1
    run = body["runs"][0]
    assert run["state"] == "RUNNING"
    assert run["runType"] == "BATCH_TRAINING"
    assert run["sport"] == "NCAABB"
    assert run["correlationId"] == "corr-1"
    assert run["activity"] == "training"
    assert run["progress"] == {"current": 2, "total": 5, "percent": 40.0}
    assert run["endedAtMillis"] is None
    assert run["outcome"] is None
    assert isinstance(run["startedAtMillis"], int)


def test_batch_run_reports_saved_network_count_and_request_body() -> None:
    service = StatusService(port=8287)
    body = {"sport": "NFL", "numberOfBatchIterations": 3}

    service.start_run(RunType.BATCH_TRAINING, "NFL", "batch-1", request_body=body)
    service.record_saved_network("batch-1")
    service.record_saved_network("batch-1")

    run = service.snapshot().to_dict()["runs"][0]
    assert run["savedNetworks"] == 2
    assert run["requestBody"] == body


def test_batch_run_starts_with_zero_saved_networks() -> None:
    service = StatusService(port=8287)

    service.start_run(RunType.BATCH_TRAINING, "NFL", "batch-1")

    run = service.snapshot().to_dict()["runs"][0]
    assert run["savedNetworks"] == 0
    assert run["requestBody"] is None


def test_non_batch_run_reports_null_saved_networks_and_request_body() -> None:
    service = StatusService(port=8287)

    service.start_run(RunType.SINGLE_TRAINING, "NFL", "single-1")

    run = service.snapshot().to_dict()["runs"][0]
    assert run["savedNetworks"] is None
    assert run["requestBody"] is None


def test_unknown_total_reports_null_progress() -> None:
    service = StatusService(port=8287)

    service.start_run(RunType.SINGLE_TRAINING, "NCAABB", "corr-1")
    service.set_activity("corr-1", "evaluating")

    assert service.snapshot().to_dict()["runs"][0]["progress"] is None


def test_ended_run_stays_listed_with_outcome() -> None:
    service = StatusService(port=8287)
    service.start_run(RunType.SIMULATION, "MLB", "corr-9")
    service.set_activity("corr-9", "ranking")
    service.end_run("corr-9", Outcome.FAILED)

    run = service.snapshot().to_dict()["runs"][0]

    assert run["state"] == "IDLE"
    assert run["runType"] == "SIMULATION"
    assert run["sport"] == "MLB"
    assert run["correlationId"] == "corr-9"
    assert run["outcome"] == "FAILED"
    assert isinstance(run["endedAtMillis"], int)
    assert run["endedAtMillis"] >= run["startedAtMillis"]


def test_finished_runs_are_kept_and_new_runs_are_appended_in_start_order() -> None:
    service = StatusService(port=8287)
    service.start_run(RunType.SINGLE_TRAINING, "NCAABB", "first")
    service.end_run("first", Outcome.COMPLETED)

    service.start_run(RunType.SIMULATION, "MLB", "second")
    service.set_activity("second", "filtering")

    runs = service.snapshot().to_dict()["runs"]
    assert [run["correlationId"] for run in runs] == ["first", "second"]
    assert runs[0]["state"] == "IDLE"
    assert runs[0]["outcome"] == "COMPLETED"
    assert runs[1]["state"] == "RUNNING"
    assert runs[1]["outcome"] is None


def test_concurrent_runs_keep_their_own_activity() -> None:
    service = StatusService(port=8287)
    service.start_run(RunType.BATCH_TRAINING, "NCAABB", "a")
    service.start_run(RunType.SIMULATION, "MLB", "b")

    service.set_activity("a", "training", Progress(current=1, total=4))
    service.set_activity("b", "scoring", Progress(current=7, total=9))
    service.end_run("a", Outcome.COMPLETED)

    runs = {run["correlationId"]: run for run in service.snapshot().to_dict()["runs"]}
    assert runs["a"]["state"] == "IDLE"
    assert runs["a"]["activity"] == "training"
    assert runs["b"]["state"] == "RUNNING"
    assert runs["b"]["activity"] == "scoring"
    assert runs["b"]["progress"] == {"current": 7, "total": 9, "percent": 77.78}


def test_concurrent_writers_and_readers_see_consistent_snapshots() -> None:
    service = StatusService(port=8287)
    errors: list[BaseException] = []

    def writer(index: int) -> None:
        try:
            for step in range(200):
                run_id = f"{index}-{step}"
                service.start_run(RunType.BATCH_TRAINING, "NCAABB", run_id)
                service.set_activity(
                    run_id, "training", Progress(current=step, total=200)
                )
                service.end_run(run_id, Outcome.COMPLETED)
        except BaseException as error:  # pragma: no cover - reported below
            errors.append(error)

    def reader() -> None:
        try:
            for _ in range(2000):
                for run in service.snapshot().to_dict()["runs"]:
                    assert run["runType"] == "BATCH_TRAINING"
                    assert run["correlationId"] is not None
        except BaseException as error:  # pragma: no cover - reported below
            errors.append(error)

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
    threads += [threading.Thread(target=reader) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []


def test_simulation_run_reports_request_metadata_and_data_locations() -> None:
    service = StatusService(port=8287)

    service.start_run(
        RunType.SIMULATION,
        "MLB",
        "corr-sim",
        request_body={"tournamentYear": 2025, "networkCount": 3},
        data_locations=["resources/MLB/data"],
    )
    run = service.snapshot().to_dict()["runs"][0]

    assert run["requestBody"] == {"tournamentYear": 2025, "networkCount": 3}
    assert run["dataLocations"] == ["resources/MLB/data"]
    assert run["savedNetworks"] is None
