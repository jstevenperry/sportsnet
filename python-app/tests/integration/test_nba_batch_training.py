import csv
import json
import time
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from sportsneurd.main import create_application
from sportsneurd.sports.nba.csv_repository import (
    ADVANCED_STATS_FILE,
    OPPONENT_STATS_FILE,
    PARTICIPANT_FILE,
    TEAM_STATS_FILE,
)

ENDPOINT = "/nba/networks/batch"
TEAMS = [f"Team {label}" for label in range(6)]


def _write_csv(path: Path, rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def _create_nba_data(root: Path) -> None:
    data_root = root / "NBA" / "data"
    for year in (2022, 2023):
        directory = data_root / str(year)
        _write_csv(
            directory / PARTICIPANT_FILE,
            [["team_name", "number_of_victories"]]
            + [[team, str(label)] for label, team in enumerate(TEAMS)],
        )
        stats_rows = [[str(label + 1)] * 25 for label in range(len(TEAMS))]
        for index, team in enumerate(TEAMS):
            stats_rows[index][0] = str(index + 1)
            stats_rows[index][1] = team
        _write_csv(directory / TEAM_STATS_FILE, [["h"] * 25, *stats_rows])
        _write_csv(directory / OPPONENT_STATS_FILE, [["h"] * 25, *stats_rows])
        advanced_rows = []
        for index, team in enumerate(TEAMS):
            row = ["0"] * 31
            row[1] = team
            row[2] = "25"
            row[3] = str(40 + index)
            row[4] = str(42 - index)
            row[5] = str(40 + index)
            row[6] = str(42 - index)
            row[7] = "1.5"
            row[8] = "0.25"
            row[9] = "2.0"
            advanced_rows.append(row)
        _write_csv(
            directory / ADVANCED_STATS_FILE,
            [["g"] * 31, ["h"] * 31, *advanced_rows],
        )
        for index, team in enumerate(TEAMS):
            abbreviation = f"T{index}"
            game = {
                "status_state": "final",
                "home_team": {"full_name": team, "abbreviation": abbreviation},
                "visitor_team": {"full_name": "Opponent", "abbreviation": "OPP"},
                "home_team_score": 100,
                "visitor_team_score": 90,
            }
            (directory / f"games_{abbreviation}.json").write_text(
                json.dumps({"data": [game]}), encoding="utf-8"
            )


@pytest.fixture
def sample_request() -> dict:
    return {
        "yearsToTrainNetwork": [2023],
        "yearsToEvaluateNetwork": [2022],
        "numberOfBatchIterations": 2,
        "networkStructureAlgorithm": "USER_DEFINED",
        "networkLayout": "51x8x6",
        "maxNumberOfTrainingEpochs": 1,
        "maxNetworkError": 1.0,
        "networkPerformanceThreshold": 0,
        "networkEvaluationIndex": 1,
        "reportingInterval": 10,
        "normalizer": "NORMALIZER_STANDARDIZE",
        "activationFunction": "RELU",
        "outputLayerActivation": "SOFTMAX",
        "outputLayerLossFunction": "SPARSE_MCXENT",
        "updater": "ADA_MAX",
        "weightInit": "XAVIER_UNIFORM",
        "learningRuleLearningRate": 0.005,
        "l2RegularizationLambda": 0.001,
        "shuffle": False,
        "seed": 17,
    }


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "resources"
    _create_nba_data(root)
    monkeypatch.setenv("SPORTSNEURD_RESOURCE_ROOT", str(root))
    monkeypatch.setenv("SPORTSNEURD_MAX_BATCH_ITERATIONS", "2")
    with TestClient(create_application()) as test_client:
        yield test_client


def _wait_for_batch(client: TestClient, run_id: str) -> dict:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        response = client.get("/status")
        assert response.status_code == 200
        run = next(
            (
                entry
                for entry in response.json()["runs"]
                if entry["correlationId"] == run_id
            ),
            None,
        )
        if run is not None and run["state"] == "IDLE":
            return run
        time.sleep(0.05)
    pytest.fail(f"Batch {run_id} did not finish within 60 seconds")


def test_batch_trains_and_persists_each_nba_network(
    client: TestClient,
    sample_request: dict,
    tmp_path: Path,
) -> None:
    response = client.post(ENDPOINT, json=sample_request)

    assert response.status_code == 202
    result = response.json()
    assert result["networkType"] == "nba"
    assert result["numberOfBatchIterations"] == 2
    run_id = result["batchTrainingRunId"]
    UUID(run_id)
    run = _wait_for_batch(client, run_id)
    assert run["outcome"] == "COMPLETED"
    assert run["savedNetworks"] == 1

    listed = client.get("/nba/networks")
    assert listed.status_code == 200
    model_ids = {network["networkId"] for network in listed.json()}
    assert len(model_ids) == 1
    directory = tmp_path / "resources" / "Networks" / "NBA"
    for model_id in model_ids:
        UUID(model_id)
        assert (directory / f"{model_id}.model.keras").is_file()
        manifest = json.loads(
            (directory / f"{model_id}.json").read_text(encoding="utf-8")
        )
        assert manifest["modelId"] == model_id
        assert manifest["correlationId"] == run_id
        assert manifest["trainingYears"] == [2023]
        assert manifest["evaluationYears"] == [2022]


def test_batch_rejects_invalid_iteration_count(
    client: TestClient, sample_request: dict
) -> None:
    sample_request["numberOfBatchIterations"] = 0
    before = len(client.get("/status").json()["runs"])
    response = client.post(ENDPOINT, json=sample_request)
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_request"
    assert len(client.get("/status").json()["runs"]) == before


def test_batch_records_unsaved_networks_below_threshold(
    client: TestClient, sample_request: dict
) -> None:
    sample_request["maxNetworkError"] = 0
    response = client.post(ENDPOINT, json=sample_request)
    assert response.status_code == 202
    run = _wait_for_batch(client, response.json()["batchTrainingRunId"])
    assert run["outcome"] == "COMPLETED"
    assert run["savedNetworks"] == 0
