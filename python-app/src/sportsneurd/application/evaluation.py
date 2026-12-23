"""Persisted-model evaluation using the artifact's fitted preprocessor."""

from collections.abc import Mapping
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from sportsneurd.domain.datasets import TrainingDataset
from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.metrics import calculate_metrics
from sportsneurd.domain.models import ModelHandle
from sportsneurd.domain.schemas import SportSchema
from sportsneurd.sports.registry import SportRegistry


class EvaluationData(Protocol):
    def build(self, sport: str, years: tuple[int, ...]) -> TrainingDataset: ...


class EvaluationModels(Protocol):
    def load(self, model_id: str, sport: str, schema: SportSchema) -> ModelHandle: ...


class EvaluationBackend(Protocol):
    def predict_scores(self, model: object, features: NDArray[Any]) -> NDArray[Any]: ...


class EvaluationService:
    def __init__(
        self,
        *,
        registry: SportRegistry,
        data: EvaluationData,
        models: EvaluationModels,
        backend: EvaluationBackend,
    ) -> None:
        self.registry = registry
        self.data = data
        self.models = models
        self.backend = backend

    def evaluate(
        self, sport: str, model_id: str, evaluation_year: int
    ) -> Mapping[str, object]:
        schema = self.registry.get(sport)
        loaded = self.models.load(model_id, schema.sport_id, schema)
        manifest = loaded.manifest
        if str(manifest.get("sport", "")).casefold() != schema.sport_id.casefold():
            raise ValidationError("model sport does not match evaluation route")
        dataset = self.data.build(schema.sport_id, (evaluation_year,))
        features = np.asarray(dataset.features, dtype=np.float64)
        labels = np.asarray(dataset.labels)
        if (
            features.ndim != 2
            or features.shape[0] == 0
            or features.shape[1] != schema.input_width
            or labels.ndim != 1
            or labels.shape[0] != features.shape[0]
            or not np.isfinite(features).all()
            or not np.issubdtype(labels.dtype, np.integer)
            or any(int(label) not in schema.output_classes for label in labels)
        ):
            raise ValidationError("evaluation dataset violates the sport schema")
        prepared = loaded.preprocessor.transform(features.tolist())
        scores = self.backend.predict_scores(loaded.model, prepared)
        metrics = calculate_metrics(
            tuple(int(label) for label in labels),
            scores.tolist(),
            schema.output_classes,
        )
        result = dict(loaded.report)
        result.update(
            {
                "yearsToEvaluateNetwork": [evaluation_year],
                "networkAccuracy": metrics.accuracy,
                "networkPrecision": metrics.precision,
                "networkRecall": metrics.recall,
                "networkF1Score": metrics.f1,
                "realNetworkAccuracy": metrics.composite,
                "networkSaved": True,
            }
        )
        return result
