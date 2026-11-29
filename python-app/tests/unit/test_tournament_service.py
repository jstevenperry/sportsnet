from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from sportsnet.adapters.sqlite_store import SQLiteEventStore
from sportsnet.application.management import ManagementService
from sportsnet.application.tournament import TournamentPlugin, TournamentService
from sportsnet.domain.errors import ValidationError
from sportsnet.domain.models import SeasonData
from sportsnet.domain.schemas import SportSchema
from sportsnet.sports.registry import SportRegistry


class _Data:
    def __init__(self) -> None:
        self.validated = False

    def load_tournament_season(self, sport: str, year: int):
        self.validated = True
        return {
            "Alpha": SeasonData("synthetic", year, "Alpha", (0.0,)),
            "Beta, Club": SeasonData("synthetic", year, "Beta, Club", (1.0,)),
        }


class _Models:
    def __init__(self) -> None:
        self.calls = 0
        self.years: dict[str, dict[str, object]] = {}

    def read_manifest(self, model_id: str, sport: str):
        years = self.years.get(
            model_id, {"trainingYears": [2020], "evaluationYears": [2021]}
        )
        return {"sport": sport, **years}

    def load(self, model_id: str, sport: str, schema: SportSchema):
        self.calls += 1
        return SimpleNamespace(
            descriptor={"networkId": model_id},
            manifest=self.read_manifest(model_id, sport),
            model=object(),
            preprocessor=SimpleNamespace(transform=lambda rows: np.asarray(rows)),
        )


class _Backend:
    def predict_scores(self, model: object, features: np.ndarray) -> np.ndarray:
        return np.asarray([[1, 0, 0], [0, 0, 1]], dtype=float)


def _service(tmp_path: Path):
    schema = SportSchema(
        sport_id="synthetic",
        display_name="Synthetic",
        feature_schema_version="test-v1",
        feature_names=("x",),
        output_classes=(0, 1, 2),
        season_years=(2024,),
        training_years=(2024,),
    )
    data = _Data()
    models = _Models()
    service = TournamentService(
        registry=SportRegistry((schema,)),
        data=data,
        models=models,
        backend=_Backend(),
        management=ManagementService(SQLiteEventStore(tmp_path / "events.sqlite")),
        plugins=(TournamentPlugin("synthetic", 2024, "2024 Ranking", "TEAM_RANKING"),),
        distance_factor=0,
    )
    return service, data, models


def test_tournament_deduplicates_models_and_renders_stable_csv(tmp_path: Path) -> None:
    service, data, models = _service(tmp_path)
    result = service.run(
        "synthetic",
        {"networkIds": ["model-b", "model-a", "model-a"], "tournamentYear": 2024},
    )
    assert data.validated
    assert models.calls == 2
    assert result == (
        'Rank,Team Name,Tournament Score\n1,"Beta, Club",4.0000\n2,Alpha,0.0000\n'
    )


def test_tournament_rejects_missing_plugin_before_model_inference(
    tmp_path: Path,
) -> None:
    service, _, models = _service(tmp_path)
    with pytest.raises(ValidationError, match="plugin"):
        service.run("synthetic", {"networkIds": ["model-a"], "tournamentYear": 2020})
    assert models.calls == 0


def _run_with_years(tmp_path: Path, years: dict[str, dict[str, object]]):
    service, _, models = _service(tmp_path)
    models.years = years
    return service, service.run(
        "synthetic",
        {"networkIds": list(years) + ["ok"], "tournamentYear": 2024},
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"trainingYears": [2024], "evaluationYears": [2021]},
        {"trainingYears": [2020], "evaluationYears": [2024]},
        {"trainingYears": [2020], "evaluationYears": [2020]},
        {"trainingYears": [2020]},
        {"trainingYears": "2020", "evaluationYears": [2021]},
    ],
)
def test_tournament_skips_models_using_the_tournament_year(
    tmp_path: Path, bad: dict[str, object]
) -> None:
    _, result = _run_with_years(tmp_path, {"bad": bad})
    # Only "ok" contributes: one model's score, not two.
    assert result == (
        'Rank,Team Name,Tournament Score\n1,"Beta, Club",2.0000\n2,Alpha,0.0000\n'
    )


def test_tournament_fails_when_every_model_uses_the_tournament_year(
    tmp_path: Path,
) -> None:
    service, _, models = _service(tmp_path)
    models.years = {"a": {"trainingYears": [2024], "evaluationYears": [2021]}}
    with pytest.raises(ValidationError, match="no valid"):
        service.run("synthetic", {"networkIds": ["a"], "tournamentYear": 2024})


def test_tournament_can_allow_evaluation_year_prediction(tmp_path: Path) -> None:
    service, _, models = _service(tmp_path)
    service.allow_evaluation_years_for_prediction = True
    models.years = {
        "eval": {"trainingYears": [2020], "evaluationYears": [2024]},
        "train": {"trainingYears": [2024], "evaluationYears": [2021]},
    }
    result = service.run(
        "synthetic", {"networkIds": ["eval", "train"], "tournamentYear": 2024}
    )
    assert "2.0000" in result


def test_tournament_logs_progress_and_year_skips(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    service, _, models = _service(tmp_path)
    models.years = {"a-bad": {"trainingYears": [2024], "evaluationYears": [2021]}}
    with caplog.at_level("INFO", logger="sportsnet.application.tournament"):
        service.run(
            "synthetic", {"networkIds": ["a-bad", "b-ok"], "tournamentYear": 2024}
        )
    messages = [record.getMessage() for record in caplog.records]
    assert any("a-bad" in m and "is a training year" in m for m in messages)
    assert any(
        "network 1 of 1" in m and "used" in m and "estimated remaining 00:00:00" in m
        for m in messages
    )
    assert any("1 of 2 requested networks are eligible" in m for m in messages)


def test_format_duration() -> None:
    from sportsnet.application.tournament import _format_duration

    assert _format_duration(3725.4) == "01:02:05"
    assert _format_duration(-1) == "00:00:00"


def test_tournament_filters_on_metadata_before_loading_any_model(
    tmp_path: Path,
) -> None:
    service, _, models = _service(tmp_path)
    models.years = {
        "bad-train": {"trainingYears": [2024], "evaluationYears": [2021]},
        "bad-eval": {"trainingYears": [2020], "evaluationYears": [2024]},
    }
    service.run(
        "synthetic",
        {"networkIds": ["bad-train", "bad-eval", "good"], "tournamentYear": 2024},
    )
    assert models.calls == 1


def test_tournament_reports_when_no_networks_are_available(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    service, _, models = _service(tmp_path)
    models.years = {"a": {"trainingYears": [2024], "evaluationYears": [2021]}}
    with caplog.at_level("INFO", logger="sportsnet.application.tournament"):
        with pytest.raises(ValidationError, match="no valid networks available"):
            service.run("synthetic", {"networkIds": ["a"], "tournamentYear": 2024})
    assert models.calls == 0
    assert any("no valid networks available" in r.getMessage() for r in caplog.records)
