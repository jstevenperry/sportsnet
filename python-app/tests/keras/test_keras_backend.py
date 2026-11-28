import weakref
from dataclasses import replace
from pathlib import Path
from threading import Event

import numpy as np
import pytest

from sportsnet.adapters.keras_backend import KerasBackend, ModelSpec
from sportsnet.adapters.sqlite_store import SQLiteEventStore
from sportsnet.application.batch import BatchService
from sportsnet.application.management import ManagementService
from sportsnet.application.training import TrainingRequest, TrainingService
from sportsnet.domain.datasets import TrainingDataset
from sportsnet.domain.errors import ValidationError
from sportsnet.domain.schemas import SportSchema
from sportsnet.sports.registry import SportRegistry

pytestmark = pytest.mark.keras


def _spec() -> ModelSpec:
    return ModelSpec(
        layout=(2, 4, 3),
        output_classes=(0, 1, 2),
        hidden_activation="RELU",
        output_activation="SOFTMAX",
        loss="SPARSE_MCXENT",
        optimizer="ADAM",
        initializer="XAVIER_UNIFORM",
        learning_rate=0.01,
        l2=0.0,
        seed=42,
    )


def test_keras_one_epoch_predictions_and_fresh_instance_roundtrip(
    tmp_path: Path,
) -> None:
    backend = KerasBackend(deterministic=True)
    spec = _spec()
    handle = backend.build(spec)
    features = np.asarray([[0.0, 1.0], [1.0, 0.0], [0.5, 0.5]], dtype=np.float32)
    labels = np.asarray([0, 1, 2], dtype=np.int64)
    result = backend.train_one_epoch(handle, features, labels)
    assert np.isfinite(result.loss)
    predictions = backend.predict_scores(handle, features)
    assert predictions.shape == (3, 3)
    assert np.isfinite(predictions).all()

    artifact = tmp_path / "model.keras"
    backend.save(handle, artifact)
    loaded = KerasBackend(deterministic=True).load(artifact, spec)
    np.testing.assert_allclose(
        backend.predict_scores(handle, features),
        KerasBackend(deterministic=True).predict_scores(loaded, features),
        rtol=1e-5,
        atol=1e-6,
    )


def test_keras_backend_rejects_incompatible_classification_options() -> None:
    backend = KerasBackend()
    invalid = replace(_spec(), output_activation="RELU")
    with pytest.raises(ValidationError, match="softmax"):
        backend.build(invalid)


def test_batch_releases_keras_models_between_iterations(tmp_path: Path) -> None:
    class TrackingBackend(KerasBackend):
        def __init__(self) -> None:
            super().__init__()
            self.models: list[weakref.ReferenceType[object]] = []

        def build(self, spec, *, batch=False):
            if self.models:
                assert self.models[-1]() is None
            handle = super().build(spec, batch=batch)
            self.models.append(weakref.ref(handle.model))
            return handle

    class Data:
        def build(self, sport, years):
            return TrainingDataset(((0.0, 1.0), (1.0, 0.0)), (0, 1))

    class Models:
        def persist_model(self, **kwargs):
            return {"networkId": kwargs["model_id"]}

    schema = SportSchema(
        sport_id="synthetic",
        display_name="Synthetic",
        feature_schema_version="v1",
        feature_names=("x", "y"),
        output_classes=(0, 1),
        season_years=(2020, 2021),
        training_years=(2020, 2021),
    )
    backend = TrackingBackend()
    management = ManagementService(SQLiteEventStore(tmp_path / "events.sqlite"))
    training = TrainingService(
        registry=SportRegistry((schema,)),
        data=Data(),
        backend=backend,
        models=Models(),
        management=management,
    )
    batch = BatchService(training=training, management=management)
    request = TrainingRequest(
        sport_id="synthetic",
        training_years=(2020,),
        evaluation_years=(2021,),
        hidden_layer_count=1,
        algorithm="USER_DEFINED",
        user_layout="2x4x2",
        max_epochs=1,
        evaluation_interval=1,
        max_network_error=0.0,
        performance_threshold=100,
        normalizer="NORMALIZER_STANDARDIZE",
        seed=3,
    )
    batch._capacity.acquire()
    batch._run("batch-id", request, 3, Event())
    batch.shutdown()
    assert len(backend.models) == 3
    assert all(model() is None for model in backend.models)


def test_batch_eager_training_matches_regular_training() -> None:
    backend = KerasBackend()
    regular = backend.build(_spec())
    batch = backend.build(_spec(), batch=True)
    features = np.asarray([[0.0, 1.0], [1.0, 0.0], [0.5, 0.5]], dtype=np.float32)
    labels = np.asarray([0, 1, 2], dtype=np.int64)
    for _ in range(3):
        regular_result = backend.train_one_epoch(regular, features, labels)
        batch_result = backend.train_one_epoch(batch, features, labels)
        assert batch_result.loss == pytest.approx(regular_result.loss, rel=1e-5)
        np.testing.assert_allclose(
            backend.predict_scores(batch, features),
            backend.predict_scores(regular, features),
            rtol=1e-5,
            atol=1e-6,
        )
