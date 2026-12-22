import csv
import json
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from sportsneurd.adapters import filesystem_resources
from sportsneurd.adapters.filesystem_resources import FilesystemDatasetProvider
from sportsneurd.adapters.keras_backend import KerasBackend
from sportsneurd.domain.errors import ValidationError
from sportsneurd.main import create_application
from sportsneurd.sports.nfl.module import NFL
from sportsneurd.sports.registry import SportRegistry


def _write_data(root: Path, year: int) -> None:
    directory = root / "NFL" / "data" / str(year)
    directory.mkdir(parents=True, exist_ok=True)
    for kind in ("Offense", "Defense"):
        with (directory / f"Team-{kind}.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow([""] * 28)
            writer.writerow([f"column{index}" for index in range(28)])
            for label in range(6):
                row = [str(label + index + 1) for index in range(28)]
                row[1] = f"Team {label}"
                writer.writerow(row)
    for label in range(6):
        team = {"abbreviation": f"T{label}", "full_name": f"Team {label}"}
        opponent = {"abbreviation": "OPP", "full_name": "Opponent"}
        games = [
            {
                "status_state": "final",
                "home_team": team,
                "visitor_team": opponent,
                "home_team_score": 14,
                "visitor_team_score": 7,
            },
            {
                "status_state": "final",
                "home_team": opponent,
                "visitor_team": team,
                "home_team_score": 10,
                "visitor_team_score": 3,
            },
        ]
        (directory / f"games_T{label}.json").write_text(
            json.dumps({"data": games}), encoding="utf-8"
        )
    if year <= 2022:
        with (directory / "tournament_result.csv").open(
            "w", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.writer(stream)
            writer.writerow(["team", "victories"])
            writer.writerows((f"Team {label}", label) for label in range(6))


@pytest.fixture
def nfl_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = tmp_path / "resources"
    for year in (2019, 2020, 2021):
        _write_data(root, year)
    monkeypatch.setenv("SPORTSNEURD_RESOURCE_ROOT", str(root))
    with TestClient(create_application()) as client:
        yield client


def _request() -> dict:
    return {
        "yearsToTrainNetwork": [2019],
        "yearsToEvaluateNetwork": [2020],
        "numberOfBatchIterations": 1,
        "networkStructureAlgorithm": "USER_DEFINED",
        "networkLayout": "48x8x6",
        "maxNumberOfTrainingEpochs": 1,
        "networkEvaluationIndex": 1,
        "maxNetworkError": 1,
        "networkPerformanceThreshold": 0,
        "seed": 17,
    }


def test_nfl_train_persist_and_simulate(nfl_client: TestClient) -> None:
    assert nfl_client.get("/nfl/trainingYears").json() == [2019, 2020, 2021]
    tournaments = nfl_client.get("/nfl/tournamentYears").json()
    assert tournaments == [2019, 2020, 2021]
    response = nfl_client.post("/nfl/networks", json=_request())
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["networkSaved"] is True
    assert result["numberOfInputs"] == 48
    assert result["numberOfOutputs"] == 6
    model_id = result["networkId"]
    assert nfl_client.get("/nfl/networks/summary").json()["totalNetworks"] == 1
    response = nfl_client.post(
        "/nfl/simulations",
        json={"networkIds": [model_id], "tournamentYear": 2021},
    )
    assert response.status_code == 200, response.text
    assert response.text.startswith(
        "Rank,Team Name,Tournament Score,Average Tournament Score\n"
    )
    assert len(list(csv.reader(response.text.splitlines()))) == 7


@pytest.mark.parametrize("results_state", ["valid", "missing", "malformed", "unknown"])
def test_nfl_simulation_logs_playoff_comparison_without_changing_csv(
    nfl_client: TestClient,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    results_state: str,
) -> None:
    directory = tmp_path / "resources" / "NFL" / "data" / "2021"
    for kind in ("Offense", "Defense"):
        with (directory / f"Team-{kind}.csv").open(
            "a", newline="", encoding="utf-8"
        ) as stream:
            writer = csv.writer(stream)
            for label in range(6, 10):
                row = [str(label + index + 1) for index in range(28)]
                row[1] = f"Team {label}"
                writer.writerow(row)
    for label in range(6, 10):
        team = {"abbreviation": f"T{label}", "full_name": f"Team {label}"}
        opponent = {"abbreviation": "OPP", "full_name": "Opponent"}
        games = [
            {
                "status_state": "final",
                "home_team": team,
                "visitor_team": opponent,
                "home_team_score": 14,
                "visitor_team_score": 7,
            }
        ]
        (directory / f"games_T{label}.json").write_text(
            json.dumps({"data": games}), encoding="utf-8"
        )
    games = [
        ("WildCard", 0, 1),
        ("WildCard", 2, 3),
        ("Division", 0, 4),
        ("Division", 2, 5),
        ("Division", 6, 7),
        ("Division", 8, 9),
        ("ConfChamp", 0, 2),
        ("ConfChamp", 6, 8),
        ("SuperBowl", 0, 6),
    ]
    path = directory / "playoff_results.csv"
    if results_state == "malformed":
        path.write_text("invalid\n", encoding="utf-8")
    elif results_state != "missing":
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(
                [
                    "Week",
                    "Day",
                    "Date",
                    "Winner/tie",
                    "",
                    "Loser/tie",
                    "Date",
                    "PtsW",
                    "PtsL",
                ]
            )
            for round_name, winner, loser in games:
                winner_name = f"Team {winner}"
                if results_state == "unknown" and winner == 0:
                    winner_name = "Unknown Team"
                writer.writerow(
                    [
                        round_name,
                        "Sun",
                        "2000-01-01",
                        winner_name,
                        "",
                        f"Team {loser}",
                        "",
                        3,
                        1,
                    ]
                )
    trained = nfl_client.post("/nfl/networks", json=_request())
    assert trained.status_code == 200, trained.text
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        response = nfl_client.post(
            "/nfl/simulations",
            json={
                "networkIds": [trained.json()["networkId"]],
                "tournamentYear": 2021,
            },
        )
    assert response.status_code == 200, response.text
    assert response.headers["x-networks-used"] == "1"
    rows = list(csv.reader(response.text.splitlines()))
    assert rows[0] == [
        "Rank",
        "Team Name",
        "Tournament Score",
        "Average Tournament Score",
    ]
    assert len(rows) == 11
    messages = [record.getMessage() for record in caplog.records]
    if results_state == "valid":
        ranks = {row[1]: int(row[0]) for row in rows[1:]}
        correct = sum(
            ranks[f"Team {winner}"] < ranks[f"Team {loser}"]
            for _, winner, loser in games
        )
        comparison = next(
            message for message in messages if "playoff comparison:\n" in message
        )
        assert "playoff comparison:\n  Networks used: 1\n" in comparison
        assert f"Overall: {correct}/9 ({100 * correct / 9:.1f}%)" in comparison
        assert "Playoff teams in top 10: 10/10" in comparison
        assert f"Champion: Team 0 (rank {ranks['Team 0']})" in comparison
        assert f"Runner-up: Team 6 (rank {ranks['Team 6']})" in comparison
        assert "Predicted bracket (fixed-slot approximation" in comparison
        assert "Super Bowl: Team " in comparison
        assert comparison.count(" -> ") == len(games)
    else:
        expected = {
            "missing": "playoff_results.csv not found",
            "malformed": "invalid playoff results header",
            "unknown": "playoff teams missing from rankings: Unknown Team",
        }[results_state]
        assert any(expected in message for message in messages)


def test_nfl_omitted_seed_and_shuffle_are_applied(
    nfl_client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "sportsneurd.application.training.random_seed", lambda: 1_099_511_627_776
    )
    monkeypatch.setattr(
        KerasBackend,
        "predict_scores",
        lambda self, handle, features: np.tile(
            [1.0, 0, 0, 0, 0, 0], (len(features), 1)
        ),
    )
    request = _request()
    del request["seed"]
    request["shuffle"] = True
    response = nfl_client.post("/nfl/networks", json=request)
    assert response.status_code == 200, response.text
    model_id = response.json()["networkId"]
    path = tmp_path / "resources" / "Networks" / "NFL" / f"{model_id}.json"
    manifest = json.loads(path.read_text())
    assert manifest["seed"] == 1_099_511_627_776
    assert manifest["trainingSettings"]["shuffle"] is True


def test_nfl_tournament_years_follow_available_and_valid_files(
    nfl_client: TestClient, tmp_path: Path
) -> None:
    directory = tmp_path / "resources" / "NFL" / "data" / "2021"
    defense = directory / "Team-Defense.csv"
    defense.unlink()
    assert nfl_client.get("/nfl/tournamentYears").json() == [2019, 2020]
    _write_data(tmp_path / "resources", 2021)
    assert nfl_client.get("/nfl/tournamentYears").json() == [2019, 2020, 2021]


def test_nfl_batch_uses_shared_training(nfl_client: TestClient, tmp_path: Path) -> None:
    request = {**_request(), "smoothTrainingData": True}
    response = nfl_client.post("/nfl/networks/batch", json=request)
    assert response.status_code == 202, response.text
    run_id = response.json()["batchTrainingRunId"]
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        run = next(
            (
                item
                for item in nfl_client.get("/status").json()["runs"]
                if item["correlationId"] == run_id
            ),
            None,
        )
        if run is not None and run["state"] == "IDLE":
            break
        time.sleep(0.05)
    else:
        pytest.fail("NFL batch did not finish")
    assert run["outcome"] == "COMPLETED"
    assert run["savedNetworks"] == 1
    networks = nfl_client.get("/nfl/networks").json()
    assert len(networks) == 1
    model_id = networks[0]["networkId"]
    manifest_path = tmp_path / "resources" / "Networks" / "NFL" / f"{model_id}.json"
    manifest = json.loads(manifest_path.read_text())
    assert manifest["smoothing"] == {"training": True, "evaluation": True}


def test_nfl_request_examples_match() -> None:
    directory = Path(__file__).parent / "requests"
    single = json.loads((directory / "nfl-training.json").read_text())
    batch = json.loads((directory / "nfl-batch-training.json").read_text())
    assert single.keys() == batch.keys()
    assert isinstance(single["yearsToTrainNetwork"], list)
    assert isinstance(single["yearsToEvaluateNetwork"], list)


def test_nfl_provider_reuses_and_invalidates_cached_seasons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_data(tmp_path, 2021)
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NFL,)))
    calls = 0
    load = filesystem_resources.load_nfl_season

    def counted(directory: Path, year: int):
        nonlocal calls
        calls += 1
        return load(directory, year)

    monkeypatch.setattr(filesystem_resources, "load_nfl_season", counted)
    first = provider.build("nfl", (2021,))
    assert provider.build("nfl", (2021,)) == first
    assert calls == 1
    season = provider.load_tournament_season("nfl", 2021)
    assert provider.load_tournament_season("nfl", 2021) is season
    assert calls == 2
    path = tmp_path / "NFL" / "data" / "2021" / "Team-Offense.csv"
    with path.open("a", encoding="utf-8") as stream:
        stream.write("\n")
    assert provider.build("nfl", (2021,)) == first
    assert provider.load_tournament_season("nfl", 2021) == season
    assert calls == 4
    path.unlink()
    with pytest.raises(ValidationError):
        provider.build("nfl", (2021,))
    with pytest.raises(ValidationError):
        provider.load_tournament_season("nfl", 2021)


@pytest.mark.parametrize(("training", "evaluation"), [(True, False), (False, True)])
def test_nfl_smoothing_is_independent_and_recorded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    training: bool,
    evaluation: bool,
) -> None:
    root = tmp_path / "resources"
    for year in (2019, 2020):
        _write_data(root, year)
    monkeypatch.setenv("SPORTSNEURD_RESOURCE_ROOT", str(root))
    train_sizes: list[int] = []
    predict_sizes: list[int] = []
    train = KerasBackend.train_one_epoch
    predict = KerasBackend.predict_scores

    def record_training(self, handle, features, labels):
        train_sizes.append(len(features))
        return train(self, handle, features, labels)

    def record_predictions(self, handle, features):
        predict_sizes.append(len(features))
        return predict(self, handle, features)

    monkeypatch.setattr(KerasBackend, "train_one_epoch", record_training)
    monkeypatch.setattr(KerasBackend, "predict_scores", record_predictions)
    request = {
        **_request(),
        "smoothTrainingData": training,
        "smoothEvaluationData": evaluation,
    }
    with TestClient(create_application()) as client:
        response = client.post("/nfl/networks", json=request)
    assert response.status_code == 200, response.text
    model_id = response.json()["networkId"]
    manifest = json.loads((root / "Networks" / "NFL" / f"{model_id}.json").read_text())
    assert train_sizes == [9 if training else 6]
    assert predict_sizes[:2] == [9 if training else 6, 9 if evaluation else 6]
    assert manifest["smoothing"] == {"training": training, "evaluation": evaluation}


def test_nfl_smoothing_settings_and_request_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "resources"
    for year in (2019, 2020):
        _write_data(root, year)
    monkeypatch.setenv("SPORTSNEURD_RESOURCE_ROOT", str(root))
    monkeypatch.setenv("SPORTSNEURD_SMOOTH_TRAINING_DATA", "true")
    request = {**_request(), "smoothTrainingData": False}
    with TestClient(create_application()) as client:
        response = client.post("/nfl/networks", json=request)
    assert response.status_code == 200, response.text
    model_id = response.json()["networkId"]
    manifest = json.loads((root / "Networks" / "NFL" / f"{model_id}.json").read_text())
    assert manifest["smoothing"] == {"training": False, "evaluation": True}


def test_smoothing_is_ignored_for_sport_without_multiplicities(
    nfl_client: TestClient,
) -> None:
    response = nfl_client.post(
        "/mlb/networks", json={**_request(), "smoothEvaluationData": True}
    )
    assert "smoothing is not configured" not in response.text
