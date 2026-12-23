import json
import os
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from sportsneurd.adapters.model_repository import FilesystemModelRepository
from sportsneurd.domain.errors import NotFoundError, RepositoryError, ValidationError
from sportsneurd.domain.metrics import ClassificationMetrics
from sportsneurd.domain.models import ModelSpec
from sportsneurd.domain.preprocessing import Preprocessor
from sportsneurd.domain.schemas import SportSchema


class _FakeBackend:
    identity = {"backend": "fake", "version": "1"}

    def __init__(self) -> None:
        self.loads = 0

    def save(self, handle: object, path: Path) -> None:
        path.write_text(json.dumps({"valid": True}), encoding="utf-8")

    def load(self, path: Path, expected_spec: ModelSpec) -> object:
        self.loads += 1
        if json.loads(path.read_text(encoding="utf-8")) != {"valid": True}:
            raise ValueError("invalid fake model")
        return {"spec": expected_spec}

    def predict_scores(self, handle: object, features: np.ndarray) -> np.ndarray:
        return np.tile(np.asarray([[0.7, 0.3]]), (len(features), 1))


def _arguments(model: object) -> dict[str, object]:
    schema = SportSchema(
        sport_id="synthetic",
        display_name="Synthetic",
        feature_schema_version="synthetic-v1",
        feature_names=("x", "y"),
        output_classes=(0, 1),
        season_years=(2020, 2021),
        training_years=(2020, 2021),
    )
    return {
        "model_id": "model-123",
        "sport": schema.sport_id,
        "schema": schema,
        "model": model,
        "model_spec": ModelSpec(
            layout=(2, 3, 2),
            output_classes=(0, 1),
            hidden_activation="RELU",
            output_activation="SOFTMAX",
            loss="SPARSE_MCXENT",
            optimizer="ADAM",
            initializer="XAVIER_UNIFORM",
            learning_rate=0.01,
            l2=0.0,
            seed=1,
        ),
        "preprocessor": Preprocessor.fit(
            [[1.0, 2.0], [2.0, 3.0]], "NORMALIZER_STANDARDIZE"
        ),
        "metrics": ClassificationMetrics(
            1.0, 1.0, 1.0, 1.0, 1.0, ((1, 0), (0, 1)), (0, 1)
        ),
        "training_years": (2020,),
        "evaluation_years": (2021,),
        "seed": 1,
        "normalizer": "NORMALIZER_STANDARDIZE",
        "stop_reason": "max_network_error_reached",
        "threshold": 70.0,
        "epochs": 4,
        "algorithm": "DEFAULT",
        "max_network_error": 0.1,
        "max_epochs": 9,
        "evaluation_interval": 3,
        "shuffle": True,
        "elapsed_time_millis": 12,
        "correlation_id": "run-1",
        "probe_features": np.asarray([[0.0, 0.0]]),
        "training_error": 0.05,
        "training_metrics": ClassificationMetrics(
            0.9, 0.8, 0.95, 0.85, 0.875, ((2, 0), (1, 1)), (0, 0, 0, 1)
        ),
    }


def test_artifacts_are_reload_validated_and_listing_avoids_model_load(
    tmp_path: Path,
) -> None:
    backend = _FakeBackend()
    repository = FilesystemModelRepository(tmp_path / "models", backend)
    report = repository.persist_model(**_arguments(object()))
    assert report["networkSaved"] is True
    assert (repository.root / "SYNTHETIC" / "model-123.model.keras").is_file()
    assert (repository.root / "SYNTHETIC" / "model-123.json").is_file()
    assert backend.loads == 1
    assert repository.list_networks("synthetic") == (report,)
    assert backend.loads == 1
    loaded = repository.load("model-123", "synthetic")
    assert loaded.report == report
    assert backend.loads == 2


def test_failed_identity_or_artifact_save_is_not_listed(tmp_path: Path) -> None:
    backend = _FakeBackend()
    repository = FilesystemModelRepository(tmp_path / "models", backend)
    arguments = _arguments(object())
    arguments["sport"] = "../escape"
    with pytest.raises(ValidationError):
        repository.persist_model(**arguments)
    assert repository.list_networks("synthetic") == ()


def test_invalid_preprocessor_is_not_published(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    arguments = _arguments(object())
    arguments["preprocessor"] = replace(arguments["preprocessor"], scales=(0.0, 1.0))
    with pytest.raises(ValidationError, match="preprocessor"):
        repository.persist_model(**arguments)
    assert not (tmp_path / "SYNTHETIC" / "model-123.model.keras").exists()
    assert not (tmp_path / "SYNTHETIC" / "model-123.json").exists()
    assert repository.list_networks("synthetic") == ()


def test_manifest_and_report_preserve_training_request_settings(
    tmp_path: Path,
) -> None:
    repository = FilesystemModelRepository(tmp_path / "models", _FakeBackend())
    report = repository.persist_model(**_arguments(object()))
    manifest_path = tmp_path / "models" / "SYNTHETIC" / "model-123.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["networkReport"] == report

    assert manifest["trainingSettings"] == {
        "maxNetworkError": 0.1,
        "maxNumberOfTrainingEpochs": 9,
        "networkEvaluationIndex": 3,
        "networkStructureAlgorithm": "DEFAULT",
        "shuffle": True,
    }
    assert report["maxNetworkError"] == 0.1
    assert report["maxNumberOfTrainingEpochs"] == 9
    assert report["networkEvaluationIndex"] == 3
    assert report["networkStructureAlgorithm"] == "DEFAULT"


def test_loading_rejects_runtime_backend_version_mismatch(tmp_path: Path) -> None:
    backend = _FakeBackend()
    repository = FilesystemModelRepository(tmp_path / "models", backend)
    repository.persist_model(**_arguments(object()))
    backend.identity = {"backend": "fake", "version": "2"}

    with pytest.raises(RepositoryError, match="version"):
        repository.load("model-123", "synthetic")


def test_report_training_error_is_the_training_data_error(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path / "models", _FakeBackend())
    report = repository.persist_model(**_arguments(object()))
    assert report["trainingError"] == 0.05
    assert report["networkRecall"] == 1.0
    assert report["trainingRecall"] == 0.95
    assert report["trainingAccuracy"] == 0.9
    assert report["trainingConfusionMatrixCsv"] == (
        "Actual\\Predicted,0,1\n0,2,0\n1,1,1\n"
    )
    assert report["confusionMatrixCsv"].startswith("Actual\\Predicted,")
    assert repository.list_networks("synthetic") == (report,)


def test_networks_are_discovered_per_sport_from_files(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    first = repository.persist_model(**_arguments(object()))
    arguments = _arguments(object())
    arguments["model_id"] = "other-id"
    arguments["sport"] = "other"
    arguments["schema"] = replace(arguments["schema"], sport_id="other")
    second = repository.persist_model(**arguments)
    assert (tmp_path / "SYNTHETIC" / "model-123.model.keras").is_file()
    assert (tmp_path / "OTHER" / "other-id.model.keras").is_file()
    assert (tmp_path / "OTHER" / "other-id.json").is_file()
    assert repository.load("other-id", "OTHER").report == second
    assert repository.list_networks("synthetic") == (first,)
    assert repository.list_networks("other") == (second,)
    assert repository.list_all_networks() == (second, first)
    assert repository.get_network("model-123", "synthetic") == first
    assert repository.get_network("unknown", "synthetic") is None


@pytest.mark.parametrize(("sport", "directory"), [("NCAABB", "NCAABB"), ("mlb", "MLB")])
def test_sport_paths_are_uppercase_and_load_case_insensitively(
    tmp_path: Path, sport: str, directory: str
) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    arguments = _arguments(object())
    arguments["sport"] = sport
    arguments["schema"] = replace(arguments["schema"], sport_id=sport)
    report = repository.persist_model(**arguments)
    assert (tmp_path / directory / "model-123.model.keras").is_file()
    assert (tmp_path / directory / "model-123.json").is_file()
    assert repository.load("model-123", sport.swapcase()).report == report
    assert repository.list_networks(sport) == (report,)


def test_listing_skips_mismatched_sport_in_manifest(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    repository.persist_model(**_arguments(object()))
    path = tmp_path / "SYNTHETIC" / "model-123.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["sport"] = "other"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    assert repository.list_networks("synthetic") == ()


@pytest.mark.parametrize("filename", ["model-123.model.keras", "model-123.json"])
def test_existing_file_collision_never_overwrites(
    tmp_path: Path, filename: str
) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    directory = tmp_path / "SYNTHETIC"
    directory.mkdir()
    existing = directory / filename
    existing.write_text("existing", encoding="utf-8")
    with pytest.raises(RepositoryError, match="already exists"):
        repository.persist_model(**_arguments(object()))
    assert existing.read_text(encoding="utf-8") == "existing"
    assert repository.list_networks("synthetic") == ()


def test_same_id_across_sports_never_overwrites(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    first = repository.persist_model(**_arguments(object()))
    arguments = _arguments(object())
    arguments["sport"] = "other"
    arguments["schema"] = replace(arguments["schema"], sport_id="other")
    with pytest.raises(RepositoryError, match="already exists"):
        repository.persist_model(**arguments)
    assert repository.list_networks("synthetic") == (first,)
    assert repository.list_networks("other") == ()


def test_listing_skips_incomplete_pairs(tmp_path: Path) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    repository.persist_model(**_arguments(object()))
    (tmp_path / "SYNTHETIC" / "model-123.model.keras").unlink()
    (tmp_path / "SYNTHETIC" / "orphan.model.keras").write_text(
        "orphan", encoding="utf-8"
    )
    assert repository.list_networks("synthetic") == ()


@pytest.mark.parametrize("hidden_id", ["._model-123", ".hidden-model"])
def test_listing_ignores_hidden_model_pairs(tmp_path: Path, hidden_id: str) -> None:
    backend = _FakeBackend()
    repository = FilesystemModelRepository(tmp_path, backend)
    report = repository.persist_model(**_arguments(object()))
    sport_root = tmp_path / "SYNTHETIC"
    (sport_root / f"{hidden_id}.json").write_bytes(b"metadata")
    (sport_root / f"{hidden_id}.model.keras").write_bytes(b"metadata")

    assert repository.list_networks("synthetic") == (report,)
    assert repository.list_all_networks() == (report,)
    assert backend.loads == 1


def test_failed_json_publication_removes_only_new_model(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = FilesystemModelRepository(tmp_path, _FakeBackend())
    real_link = os.link

    def failing_link(source, destination):
        if str(destination).endswith(".json"):
            raise FileExistsError("simulated collision")
        real_link(source, destination)

    monkeypatch.setattr(os, "link", failing_link)
    with pytest.raises(RepositoryError, match="already exists"):
        repository.persist_model(**_arguments(object()))
    assert not (tmp_path / "SYNTHETIC" / "model-123.model.keras").exists()
    assert repository.list_networks("synthetic") == ()


def test_read_manifest_reads_metadata_without_loading_the_model(
    tmp_path: Path,
) -> None:
    backend = _FakeBackend()
    repository = FilesystemModelRepository(tmp_path / "models", backend)
    repository.persist_model(**_arguments(object()))
    loads = backend.loads
    manifest = repository.read_manifest("model-123", "synthetic")
    assert manifest["modelId"] == "model-123"
    assert "trainingYears" in manifest and "evaluationYears" in manifest
    assert backend.loads == loads
    with pytest.raises(NotFoundError):
        repository.read_manifest("unknown", "synthetic")
    (tmp_path / "models" / "SYNTHETIC" / "model-123.json").write_text("{bad")
    with pytest.raises(RepositoryError):
        repository.read_manifest("model-123", "synthetic")
