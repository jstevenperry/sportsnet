"""Filesystem network pairs; each ``{id}.json`` manifest is the network record."""

import json
import os
import re
import shutil
import tempfile
from collections.abc import Mapping
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from sportsneurd.domain.errors import NotFoundError, RepositoryError, ValidationError
from sportsneurd.domain.metrics import (
    ClassificationMetrics,
    evaluation_report_fields,
    training_report_fields,
)
from sportsneurd.domain.models import ModelHandle, ModelSpec
from sportsneurd.domain.preprocessing import Preprocessor
from sportsneurd.domain.schemas import SportSchema


class ArtifactBackend(Protocol):
    @property
    def identity(self) -> dict[str, str]: ...

    def save(self, handle: object, path: Path) -> None: ...

    def load(self, path: Path, expected_spec: ModelSpec) -> object: ...

    def predict_scores(
        self, handle: object, features: NDArray[Any]
    ) -> NDArray[Any]: ...


class FilesystemModelRepository:
    def __init__(self, root: Path, backend: ArtifactBackend) -> None:
        self.root = root.resolve()
        self.backend = backend
        self.root.mkdir(parents=True, exist_ok=True)

    def persist_model(
        self,
        *,
        model_id: str,
        sport: str,
        schema: SportSchema,
        model: object,
        model_spec: ModelSpec,
        preprocessor: Preprocessor,
        metrics: ClassificationMetrics,
        training_years: tuple[int, ...],
        evaluation_years: tuple[int, ...],
        seed: int,
        normalizer: str,
        stop_reason: str,
        threshold: float,
        epochs: int,
        algorithm: str,
        max_network_error: float,
        max_epochs: int,
        evaluation_interval: int,
        shuffle: bool,
        elapsed_time_millis: int,
        correlation_id: str,
        probe_features: NDArray[Any],
        training_error: float,
        training_metrics: ClassificationMetrics,
        smooth_training_data: bool = False,
        smooth_evaluation_data: bool = False,
    ) -> Mapping[str, object]:
        _validate_path_segment(sport, "sport")
        _validate_path_segment(model_id, "model id")
        if sport.casefold() != schema.sport_id.casefold():
            raise ValidationError("model sport does not match schema")
        if not model_spec.layout or (
            model_spec.layout[0] != schema.input_width
            or model_spec.layout[-1] != schema.output_width
        ):
            raise ValidationError("model architecture does not match schema dimensions")
        if not _valid_preprocessor(preprocessor, schema.input_width):
            raise ValidationError("preprocessor state is invalid for model input")
        sport_root = self._sport_root(sport)
        sport_root.mkdir(parents=True, exist_ok=True)
        _fsync_directory(self.root)
        final_artifact = sport_root / f"{model_id}.model.keras"
        final_manifest = sport_root / f"{model_id}.json"
        if (
            final_artifact.exists()
            or final_manifest.exists()
            or self._id_in_any_sport(model_id)
        ):
            raise RepositoryError("model identifier already exists")
        temporary = Path(tempfile.mkdtemp(prefix=".model-write-", dir=sport_root))
        artifact_published = manifest_published = False
        try:
            artifact_path = temporary / "model.keras"
            try:
                self.backend.save(model, artifact_path)
            except Exception as error:
                raise RepositoryError(
                    "backend failed to save model artifact"
                ) from error
            _fsync_file(artifact_path)
            report = _network_report(
                model_id=model_id,
                sport=sport,
                schema=schema,
                model_spec=model_spec,
                metrics=metrics,
                training_error=training_error,
                training_metrics=training_metrics,
                training_years=training_years,
                evaluation_years=evaluation_years,
                normalizer=normalizer,
                stop_reason=stop_reason,
                threshold=threshold,
                epochs=epochs,
                algorithm=algorithm,
                max_network_error=max_network_error,
                max_epochs=max_epochs,
                evaluation_interval=evaluation_interval,
                shuffle=shuffle,
                elapsed_time_millis=elapsed_time_millis,
                correlation_id=correlation_id,
            )
            manifest = {
                "artifactFormat": "keras-v1",
                "artifactVersion": 1,
                "modelId": model_id,
                "sport": sport,
                "featureSchemaVersion": schema.feature_schema_version,
                "featureNames": schema.feature_names,
                "featureNamesHash": _feature_hash(schema.feature_names),
                "outputClasses": schema.output_classes,
                "architecture": model_spec.layout,
                "modelSpec": asdict(model_spec),
                "backend": self.backend.identity,
                "preprocessor": asdict(preprocessor),
                "trainingYears": training_years,
                "evaluationYears": evaluation_years,
                "seed": seed,
                "normalizer": normalizer,
                "smoothing": {
                    "training": smooth_training_data,
                    "evaluation": smooth_evaluation_data,
                },
                "metrics": asdict(metrics),
                "trainingError": training_error,
                "trainingMetrics": asdict(replace(training_metrics, predictions=())),
                "stopReason": stop_reason,
                "threshold": threshold,
                "thresholdDecision": True,
                "epochs": epochs,
                "trainingSettings": {
                    "networkStructureAlgorithm": algorithm,
                    "maxNetworkError": max_network_error,
                    "maxNumberOfTrainingEpochs": max_epochs,
                    "networkEvaluationIndex": evaluation_interval,
                    "shuffle": shuffle,
                },
                "elapsedTimeMillis": elapsed_time_millis,
                "correlationId": correlation_id,
                "createdAt": datetime.now(UTC).isoformat(),
                "applicationVersion": "0.1.0",
                "networkReport": report,
            }
            manifest_path = temporary / "manifest.json"
            manifest_path.write_text(
                json.dumps(
                    manifest, allow_nan=False, sort_keys=True, separators=(",", ":")
                ),
                encoding="utf-8",
            )
            _fsync_file(manifest_path)
            _fsync_directory(temporary)
            try:
                reloaded = self.backend.load(artifact_path, model_spec)
                probe = self.backend.predict_scores(reloaded, probe_features)
            except Exception as error:
                raise RepositoryError(
                    "saved artifact failed reload validation"
                ) from error
            if (
                probe.ndim != 2
                or probe.shape[0] != len(probe_features)
                or probe.shape[1] != schema.output_width
                or not np.isfinite(probe).all()
            ):
                raise RepositoryError(
                    "saved artifact returned invalid probe predictions"
                )
            try:
                try:
                    os.link(artifact_path, final_artifact)
                    artifact_published = True
                    os.link(manifest_path, final_manifest)
                    manifest_published = True
                except FileExistsError as error:
                    raise RepositoryError("model identifier already exists") from error
                _fsync_directory(sport_root)
            except OSError as error:
                raise RepositoryError("model file publication failed") from error
            return report
        finally:
            if artifact_published and not manifest_published:
                final_artifact.unlink()
            if temporary.exists():
                shutil.rmtree(temporary)

    def get_network(self, model_id: str, sport: str) -> Mapping[str, object] | None:
        _validate_path_segment(model_id, "model id")
        if not (self._sport_root(sport) / f"{model_id}.json").is_file():
            return None
        return _manifest_mapping(self.read_manifest(model_id, sport), "networkReport")

    def list_networks(self, sport: str) -> tuple[Mapping[str, object], ...]:
        """Return reports for every complete, readable network in ``sport``."""
        sport_root = self._sport_root(sport)
        if not sport_root.is_dir():
            return ()
        reports: list[Mapping[str, object]] = []
        for manifest_path in sorted(sport_root.glob("*.json")):
            if manifest_path.name.startswith("."):
                continue
            model_id = manifest_path.name.removesuffix(".json")
            if not (sport_root / f"{model_id}.model.keras").is_file():
                continue
            try:
                manifest = self.read_manifest(model_id, sport)
                reports.append(_manifest_mapping(manifest, "networkReport"))
            except (NotFoundError, RepositoryError, ValueError):
                continue
        return tuple(reports)

    def list_all_networks(self) -> tuple[Mapping[str, object], ...]:
        """Return reports for every complete, readable network in every sport."""
        if not self.root.is_dir():
            return ()
        reports: list[Mapping[str, object]] = []
        for sport_root in sorted(self.root.iterdir()):
            if sport_root.is_dir() and re.fullmatch(r"[A-Za-z0-9_-]+", sport_root.name):
                reports.extend(self.list_networks(sport_root.name))
        return tuple(reports)

    def read_manifest(self, model_id: str, sport: str) -> dict[str, Any]:
        """Read only the model's ``{id}.json`` metadata, without loading the model."""
        _validate_path_segment(model_id, "model id")
        manifest_path = self._sport_root(sport) / f"{model_id}.json"
        if not manifest_path.is_file():
            raise NotFoundError(f"unknown persisted model: {model_id}")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise RepositoryError("model manifest is missing or corrupt") from error
        if not isinstance(manifest, dict):
            raise RepositoryError("model manifest is missing or corrupt")
        if (
            manifest.get("modelId") != model_id
            or str(manifest.get("sport", "")).casefold() != sport.casefold()
        ):
            raise RepositoryError("model identity does not match its manifest")
        return manifest

    def load(
        self, model_id: str, sport: str, schema: SportSchema | None = None
    ) -> ModelHandle:
        sport_root = self._sport_root(sport)
        manifest = self.read_manifest(model_id, sport)
        report = _manifest_mapping(manifest, "networkReport")
        if (
            manifest.get("artifactFormat") != "keras-v1"
            or manifest.get("artifactVersion") != 1
        ):
            raise RepositoryError("unsupported model artifact format or version")
        if manifest.get("backend") != self.backend.identity:
            raise RepositoryError("model backend/runtime version mismatch")
        if schema is not None:
            if (
                manifest.get("featureSchemaVersion") != schema.feature_schema_version
                or tuple(manifest.get("featureNames", ())) != schema.feature_names
                or manifest.get("featureNamesHash")
                != _feature_hash(schema.feature_names)
                or tuple(manifest.get("outputClasses", ())) != schema.output_classes
            ):
                raise RepositoryError(
                    "model schema does not match requested sport schema"
                )
        try:
            spec = _model_spec_from_manifest(_manifest_mapping(manifest, "modelSpec"))
            preprocessor_data = _manifest_mapping(manifest, "preprocessor")
            preprocessor = Preprocessor(
                method=_manifest_string(preprocessor_data, "method"),
                offsets=_manifest_numbers(preprocessor_data, "offsets"),
                scales=_manifest_numbers(preprocessor_data, "scales"),
                constant_columns=_manifest_bools(preprocessor_data, "constant_columns"),
            )
            if schema is not None and (
                spec.layout[0] != schema.input_width
                or spec.layout[-1] != schema.output_width
                or spec.output_classes != schema.output_classes
            ):
                raise RepositoryError(
                    "model architecture does not match requested sport schema"
                )
            model = self.backend.load(sport_root / f"{model_id}.model.keras", spec)
            probe = np.zeros((1, spec.layout[0]), dtype=np.float64)
            predictions = self.backend.predict_scores(model, probe)
        except Exception as error:
            raise RepositoryError(
                "model artifact failed compatibility validation"
            ) from error
        if (
            predictions.shape != (1, len(spec.output_classes))
            or not np.isfinite(predictions).all()
            or not _valid_preprocessor(preprocessor, spec.layout[0])
        ):
            raise RepositoryError("model artifact produced invalid shape or state")
        return ModelHandle(report, manifest, model, preprocessor, spec)

    def _id_in_any_sport(self, model_id: str) -> bool:
        if not self.root.is_dir():
            return False
        return any(
            (sport_root / f"{model_id}.json").exists()
            or (sport_root / f"{model_id}.model.keras").exists()
            for sport_root in self.root.iterdir()
            if sport_root.is_dir()
        )

    def _sport_root(self, sport: str) -> Path:
        _validate_path_segment(sport, "sport")
        return self.root / sport.upper()


def _validate_path_segment(value: str, label: str) -> None:
    if not value or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValidationError(f"invalid {label}")


def _feature_hash(names: tuple[str, ...]) -> str:
    import hashlib

    return hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()


def _valid_preprocessor(preprocessor: Preprocessor, width: int) -> bool:
    return (
        len(preprocessor.offsets) == width
        and len(preprocessor.scales) == width
        and len(preprocessor.constant_columns) == width
        and preprocessor.method
        in {
            "NORMALIZER_STANDARDIZE",
            "NORMALIZER_ZERO_TO_ONE",
            "NORMALIZER_NEGATIVE_ONE_TO_ONE",
        }
        and bool(np.isfinite(preprocessor.offsets).all())
        and bool(np.isfinite(preprocessor.scales).all())
        and all(scale > 0 for scale in preprocessor.scales)
    )


def _network_report(
    *,
    model_id: str,
    sport: str,
    schema: SportSchema,
    model_spec: ModelSpec,
    metrics: ClassificationMetrics,
    training_error: float,
    training_metrics: ClassificationMetrics,
    training_years: tuple[int, ...],
    evaluation_years: tuple[int, ...],
    normalizer: str,
    stop_reason: str,
    threshold: float,
    epochs: int,
    algorithm: str,
    max_network_error: float,
    max_epochs: int,
    evaluation_interval: int,
    shuffle: bool,
    elapsed_time_millis: int,
    correlation_id: str,
) -> dict[str, object]:
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    return {
        "networkId": model_id,
        "networkType": sport,
        "numberOfInputs": schema.input_width,
        "numberOfOutputs": schema.output_width,
        "yearsToTrainNetwork": list(training_years),
        "yearsToEvaluateNetwork": list(evaluation_years),
        "networkLayout": "x".join(map(str, model_spec.layout)),
        "activationFunction": model_spec.hidden_activation,
        "outputLayerActivation": model_spec.output_activation,
        "lossFunction": model_spec.loss,
        "outputLayerLossFunction": model_spec.loss,
        "numberOfEpochs": epochs,
        "maxNumberOfTrainingEpochs": max_epochs,
        "networkEvaluationIndex": evaluation_interval,
        "maxNetworkError": max_network_error,
        "shuffle": shuffle,
        "epochStatsIndexCount": epochs,
        "weightInit": model_spec.initializer,
        "updater": model_spec.optimizer,
        "learningRuleLearningRate": model_spec.learning_rate,
        "beta1DecayScaleValue": 0.9,
        "l2RegularizationLambda": model_spec.l2,
        "normalizer": normalizer,
        "whenTrained": now,
        "networkSaved": True,
        **evaluation_report_fields(metrics, schema.output_classes),
        **training_report_fields(training_metrics, schema.output_classes),
        "trainingError": training_error,
        "networkThreshold": threshold,
        "networkPerformanceThreshold": threshold,
        "networkStructureAlgorithm": algorithm,
        "numberOfHiddenLayers": len(model_spec.layout) - 2,
        "batchTrainingRunId": correlation_id,
        "featureSchemaVersion": schema.feature_schema_version,
        "elapsedTimeMillis": elapsed_time_millis,
        "stopReason": stop_reason,
    }


def _manifest_mapping(payload: Mapping[str, object], key: str) -> Mapping[str, object]:
    value = payload.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"manifest field {key} must be an object")
    return value


def _model_spec_from_manifest(values: Mapping[str, object]) -> ModelSpec:
    return ModelSpec(
        layout=_manifest_ints(values, "layout"),
        output_classes=_manifest_ints(values, "output_classes"),
        hidden_activation=_manifest_string(values, "hidden_activation"),
        output_activation=_manifest_string(values, "output_activation"),
        loss=_manifest_string(values, "loss"),
        optimizer=_manifest_string(values, "optimizer"),
        initializer=_manifest_string(values, "initializer"),
        learning_rate=_as_float(values.get("learning_rate")),
        l2=_as_float(values.get("l2")),
        seed=_as_int(values.get("seed")),
    )


def _manifest_string(payload: Mapping[str, object], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        raise ValueError(f"manifest field {key} must be a string")
    return value


def _manifest_strings(payload: Mapping[str, object], key: str) -> tuple[str, ...]:
    value = payload.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"manifest field {key} must be a string array")
    return tuple(value)


def _manifest_ints(payload: Mapping[str, object], key: str) -> tuple[int, ...]:
    value = payload.get(key)
    if not isinstance(value, (list, tuple)) or not all(
        isinstance(item, int) and not isinstance(item, bool) for item in value
    ):
        raise ValueError(f"manifest field {key} must be an integer array")
    return tuple(value)


def _manifest_numbers(payload: Mapping[str, object], key: str) -> tuple[float, ...]:
    value = payload.get(key)
    if not isinstance(value, list) or not all(
        isinstance(item, (int, float))
        and not isinstance(item, bool)
        and np.isfinite(item)
        for item in value
    ):
        raise ValueError(f"manifest field {key} must be a finite numeric array")
    return tuple(float(item) for item in value)


def _manifest_bools(payload: Mapping[str, object], key: str) -> tuple[bool, ...]:
    value = payload.get(key)
    if not isinstance(value, list) or not all(isinstance(item, bool) for item in value):
        raise ValueError(f"manifest field {key} must be a boolean array")
    return tuple(value)


def _as_int(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError("manifest integer value is invalid")
    return value


def _as_float(value: object) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError("manifest numeric value is invalid")
    result = float(value)
    if not np.isfinite(result):
        raise ValueError("manifest numeric value must be finite")
    return result


def _fsync_file(path: Path) -> None:
    with path.open("rb") as stream:
        os.fsync(stream.fileno())


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
