import gc
import weakref
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from sportsneurd.application.tournament import TournamentService
from sportsneurd.domain.errors import (
    NotFoundError,
    RepositoryError,
    SimulationCancelled,
    ValidationError,
)
from sportsneurd.domain.models import SeasonData
from sportsneurd.domain.schemas import SportSchema
from sportsneurd.sports.nfl.playoff_results import ROUNDS, PlayoffGame
from sportsneurd.sports.registry import SportRegistry
from sportsneurd.status import Outcome, Progress, RunType, StatusService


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
        if model_id == "broken":
            raise RepositoryError("invalid artifact")
        return SimpleNamespace(
            report={"networkId": model_id},
            manifest=self.read_manifest(model_id, sport),
            model=object(),
            preprocessor=SimpleNamespace(transform=lambda rows: np.asarray(rows)),
        )


class _Backend:
    def predict_scores(self, model: object, features: np.ndarray) -> np.ndarray:
        return np.asarray([[1, 0, 0], [0, 0, 1]], dtype=float)


def _synthetic_worker_dependencies():
    """Module-level so spawned worker processes can import it."""
    return _Models(), _Backend()


def _service(
    tmp_path: Path,
    *,
    status: StatusService | None = None,
    max_workers: int = 1,
    worker_factory=None,
):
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
        available_tournament_years=lambda sport: (2024,),
        distance_factor=0,
        status=status,
        max_workers=max_workers,
        worker_factory=worker_factory,
    )
    return service, data, models


def test_process_pool_matches_sequential_results_and_logs_skips(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    networks = {"networkIds": ["model-a", "broken", "model-b"], "tournamentYear": 2024}
    sequential, _, _ = _service(tmp_path)
    pooled, _, _ = _service(
        tmp_path,
        max_workers=2,
        worker_factory=_synthetic_worker_dependencies,
    )
    expected = sequential.run_counted("synthetic", networks)
    with caplog.at_level("WARNING", logger="sportsneurd.application.tournament"):
        assert pooled.run_counted("synthetic", networks) == expected
    assert expected[1] == 2
    assert "Simulation skipping network broken: invalid artifact" in [
        record.getMessage() for record in caplog.records
    ]


def test_process_pool_requires_worker_factory(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="worker factory"):
        _service(tmp_path, max_workers=2)


def test_process_pool_cancellation_reports_cancelled(tmp_path: Path) -> None:
    status = _CancelAfterFirstScore()
    service, _, _ = _service(
        tmp_path,
        status=status,
        max_workers=2,
        worker_factory=_synthetic_worker_dependencies,
    )
    status.service = service

    with pytest.raises(SimulationCancelled):
        service.run(
            "synthetic",
            {"networkIds": ["model-a", "model-b"], "tournamentYear": 2024},
        )

    assert ("activity", "scoring", Progress(2, 2)) not in status.calls
    assert status.calls[-1] == ("end", Outcome.CANCELLED)


def test_tournament_deduplicates_models_and_renders_stable_csv(tmp_path: Path) -> None:
    service, data, models = _service(tmp_path)
    result = service.run(
        "synthetic",
        {"networkIds": ["model-b", "model-a", "model-a"], "tournamentYear": 2024},
    )
    assert data.validated
    assert models.calls == 2
    assert result == (
        "Rank,Team Name,Tournament Score,Average Tournament Score\n"
        '1,"Beta, Club",4.0000,2.0000\n2,Alpha,0.0000,0.0000\n'
    )


def test_tournament_collects_cyclic_models_between_scores(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, models = _service(tmp_path)
    references: list[weakref.ReferenceType] = []
    load = models.load

    class CyclicModel:
        def __init__(self) -> None:
            self.cycle = self

    def load_cyclic(model_id: str, sport: str, schema: SportSchema):
        assert all(reference() is None for reference in references)
        handle = load(model_id, sport, schema)
        handle.model = CyclicModel()
        references.append(weakref.ref(handle.model))
        return handle

    monkeypatch.setattr(models, "load", load_cyclic)
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        service.run("synthetic", {"networkIds": ["a", "b"], "tournamentYear": 2024})
        assert len(references) == 2
        assert all(reference() is None for reference in references)
    finally:
        if was_enabled:
            gc.enable()
        gc.collect()


@pytest.mark.parametrize("fail", [False, True])
def test_tournament_collects_after_skipped_or_failed_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: bool
) -> None:
    service, _, models = _service(tmp_path)
    collections: list[int] = []
    monkeypatch.setattr(gc, "collect", lambda: collections.append(models.calls) or 0)

    def fail_load(model_id: str, sport: str, schema: SportSchema):
        models.calls += 1
        if fail:
            raise RuntimeError("unexpected failure")
        raise RepositoryError("invalid artifact")

    monkeypatch.setattr(models, "load", fail_load)
    with pytest.raises(RuntimeError if fail else ValidationError):
        service.run("synthetic", {"networkIds": ["a"], "tournamentYear": 2024})
    assert collections == [1]


def test_tournament_rejects_year_without_season_data_before_model_inference(
    tmp_path: Path,
) -> None:
    service, _, models = _service(tmp_path)
    with pytest.raises(ValidationError, match="no tournament season data"):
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
        "Rank,Team Name,Tournament Score,Average Tournament Score\n"
        '1,"Beta, Club",2.0000,2.0000\n2,Alpha,0.0000,0.0000\n'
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


def test_tournament_logs_one_drop_summary_before_progress(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, models = _service(tmp_path)
    models.years = {
        "bad-train": {"trainingYears": [2024], "evaluationYears": [2021]},
        "bad-eval": {"trainingYears": [2020], "evaluationYears": [2024]},
        "wrong-sport": {"sport": "other"},
    }
    read_manifest = models.read_manifest

    def read_with_errors(model_id: str, sport: str):
        if model_id == "missing":
            raise NotFoundError("missing manifest")
        if model_id == "corrupt":
            raise RepositoryError("corrupt manifest")
        return read_manifest(model_id, sport)

    monkeypatch.setattr(models, "read_manifest", read_with_errors)
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        service.run(
            "synthetic",
            {
                "networkIds": [
                    "bad-train",
                    "bad-eval",
                    "wrong-sport",
                    "missing",
                    "corrupt",
                    "good",
                    "bad-train",
                ],
                "tournamentYear": 2024,
            },
        )
    messages = [record.getMessage() for record in caplog.records]
    assert len(messages) == 3
    assert messages[0] == (
        "Simulation 2024: 1 of 6 requested networks are eligible; 5 dropped"
    )
    assert "network 1 of 1 (good) used" in messages[1]
    assert "estimated remaining 00:00:00" in messages[1]
    assert messages[2] == "Simulation 2024 ranking: 1 networks used for 2 teams"
    assert models.calls == 1


def test_tournament_logs_zero_drops(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    service, _, _ = _service(tmp_path)
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        service.run("synthetic", {"networkIds": ["good"], "tournamentYear": 2024})
    assert caplog.records[0].getMessage() == (
        "Simulation 2024: 1 of 1 requested networks are eligible; 0 dropped"
    )


def test_format_duration() -> None:
    from sportsneurd.application.tournament import _format_duration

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
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        with pytest.raises(ValidationError, match="no valid networks available"):
            service.run("synthetic", {"networkIds": ["a"], "tournamentYear": 2024})
    assert models.calls == 0
    assert any(
        "0 of 1 requested networks are eligible; 1 dropped" in r.getMessage()
        for r in caplog.records
    )
    assert any("no valid networks available" in r.getMessage() for r in caplog.records)


def test_tournament_still_warns_about_scoring_failures(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, _, models = _service(tmp_path)
    load = models.load

    def load_with_error(model_id: str, sport: str, schema: SportSchema):
        if model_id == "broken":
            raise RepositoryError("invalid artifact")
        return load(model_id, sport, schema)

    monkeypatch.setattr(models, "load", load_with_error)
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        service.run(
            "synthetic", {"networkIds": ["broken", "good"], "tournamentYear": 2024}
        )
    messages = [record.getMessage() for record in caplog.records]
    assert (
        "Simulation 2024: 2 of 2 requested networks are eligible; 0 dropped" in messages
    )
    assert "Simulation skipping network broken: invalid artifact" in messages


def test_nfl_comparison_logs_only_networks_actually_used(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    service, data, models = _service(tmp_path)
    schema = replace(service.registry.get("synthetic"), sport_id="nfl")
    service.registry = SportRegistry((schema,))
    service.available_tournament_years = lambda sport: (2024,)
    service.nfl_playoff_results = lambda year: tuple(
        PlayoffGame(round_name, "Alpha", "Beta, Club", 3, 1) for round_name in ROUNDS
    )
    monkeypatch.setattr(
        data,
        "load_tournament_season",
        lambda sport, year: {
            "Alpha": SeasonData("nfl", year, "Alpha", (0.0,)),
            "Beta, Club": SeasonData("nfl", year, "Beta, Club", (1.0,)),
        },
    )
    load = models.load

    def load_with_error(model_id: str, sport: str, schema: SportSchema):
        if model_id == "broken":
            raise RepositoryError("invalid artifact")
        return load(model_id, sport, schema)

    monkeypatch.setattr(models, "load", load_with_error)
    with caplog.at_level("INFO", logger="sportsneurd.application.tournament"):
        _, used = service.run_counted(
            "nfl", {"networkIds": ["broken", "good"], "tournamentYear": 2024}
        )
    assert used == 1
    assert any(
        "2 of 2 requested networks are eligible" in record.getMessage()
        for record in caplog.records
    )
    assert any(
        "playoff comparison:\n  Networks used: 1\n" in record.getMessage()
        for record in caplog.records
    )


class _RecordingStatus(StatusService):
    """Records status calls in order so tests can assert the phase sequence."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple] = []

    def start_run(self, run_type, sport, correlation_id, **kwargs):
        self.calls.append(("start", run_type, sport))
        super().start_run(run_type, sport, correlation_id, **kwargs)

    def set_activity(
        self, correlation_id, activity, progress=None, estimated_remaining_seconds=None
    ):
        self.calls.append(("activity", activity, progress))
        super().set_activity(
            correlation_id,
            activity,
            progress,
            estimated_remaining_seconds=estimated_remaining_seconds,
        )

    def end_run(self, correlation_id, outcome):
        self.calls.append(("end", outcome))
        super().end_run(correlation_id, outcome)


def test_simulation_reports_filter_score_rank_phases_to_status(
    tmp_path: Path,
) -> None:
    status = _RecordingStatus()
    service, _, models = _service(tmp_path, status=status)
    service.run(
        "synthetic",
        {"networkIds": ["model-a", "model-b"], "tournamentYear": 2024},
    )
    assert status.calls == [
        ("start", RunType.SIMULATION, "synthetic"),
        ("activity", "filtering", None),
        ("activity", "scoring", Progress(1, 2)),
        ("activity", "scoring", Progress(2, 2)),
        ("activity", "ranking", None),
        ("end", Outcome.COMPLETED),
    ]


def test_failed_simulation_reports_failed_outcome_to_status(tmp_path: Path) -> None:
    status = _RecordingStatus()
    service, _, models = _service(tmp_path, status=status)
    models.years = {"a": {"trainingYears": [2024], "evaluationYears": [2021]}}
    with pytest.raises(ValidationError):
        service.run("synthetic", {"networkIds": ["a"], "tournamentYear": 2024})
    assert status.calls[0] == ("start", RunType.SIMULATION, "synthetic")
    assert status.calls[-1] == ("end", Outcome.FAILED)


class _CancelAfterFirstScore(_RecordingStatus):
    """Requests cancellation while the first network is being scored."""

    service: TournamentService | None = None

    def set_activity(
        self, correlation_id, activity, progress=None, estimated_remaining_seconds=None
    ):
        super().set_activity(
            correlation_id,
            activity,
            progress,
            estimated_remaining_seconds=estimated_remaining_seconds,
        )
        if activity == "scoring" and progress == Progress(1, 2):
            assert self.service is not None
            assert self.service.cancel(correlation_id)


def test_simulation_cancelled_before_next_network_reports_cancelled(
    tmp_path: Path,
) -> None:
    status = _CancelAfterFirstScore()
    service, _, _ = _service(tmp_path, status=status)
    status.service = service

    with pytest.raises(SimulationCancelled):
        service.run(
            "synthetic",
            {"networkIds": ["model-a", "model-b"], "tournamentYear": 2024},
        )

    assert ("activity", "scoring", Progress(2, 2)) not in status.calls
    assert status.calls[-1] == ("end", Outcome.CANCELLED)


def test_cancel_returns_false_for_inactive_simulation(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path)
    assert service.cancel("not-a-run") is False
