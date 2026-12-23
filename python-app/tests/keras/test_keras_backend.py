import subprocess
import sys
import textwrap
import weakref
from dataclasses import replace
from pathlib import Path
from threading import Event

import numpy as np
import pytest

from sportsneurd.adapters.keras_backend import KerasBackend, ModelSpec
from sportsneurd.application.batch import BatchService
from sportsneurd.application.training import TrainingRequest, TrainingService
from sportsneurd.domain.datasets import TrainingDataset
from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.schemas import SportSchema
from sportsneurd.sports.registry import SportRegistry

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


def test_predict_scores_runs_in_large_chunks() -> None:
    backend = KerasBackend(deterministic=True)
    handle = backend.build(_spec())
    calls: list[int] = []

    class CountingModel:
        def __init__(self, model: object) -> None:
            self.model = model

        def __call__(self, values: np.ndarray, training: bool = False) -> object:
            calls.append(len(values))
            return self.model(values, training=training)

    counted = replace(handle, model=CountingModel(handle.model))
    features = np.random.default_rng(3).uniform(0.0, 1.0, (70_000, 2))
    predictions = backend.predict_scores(counted, features)
    assert predictions.shape == (70_000, 3)
    assert calls == [32_000, 32_000, 6_000]


def test_predict_scores_result_per_game_is_independent_of_chunk() -> None:
    backend = KerasBackend(deterministic=True)
    handle = backend.build(_spec())
    features = np.random.default_rng(5).uniform(0.0, 1.0, (70_000, 2))
    full = backend.predict_scores(handle, features)

    boundary_rows = np.array([0, 31_999, 32_000, 63_999, 64_000, 69_999])
    subset = backend.predict_scores(handle, features[boundary_rows])
    np.testing.assert_allclose(subset, full[boundary_rows], rtol=1e-6, atol=1e-6)

    order = np.random.default_rng(9).permutation(len(features))
    shuffled = backend.predict_scores(handle, features[order])
    np.testing.assert_allclose(shuffled, full[order], rtol=1e-6, atol=1e-6)


def test_keras_backend_rejects_incompatible_classification_options() -> None:
    backend = KerasBackend()
    invalid = replace(_spec(), output_activation="RELU")
    with pytest.raises(ValidationError, match="softmax"):
        backend.build(invalid)


@pytest.mark.parametrize("batch", [False, True])
def test_large_seed_is_reproducible_and_uses_high_bits(batch: bool) -> None:
    backend = KerasBackend()
    large = replace(_spec(), seed=1_099_511_627_776)
    low = replace(_spec(), seed=0)
    features = np.asarray([[0.5, 1.0], [1.0, 0.5]], dtype=np.float32)
    first = backend.predict_scores(backend.build(large, batch=batch), features)
    repeated = backend.predict_scores(backend.build(large, batch=batch), features)
    different = backend.predict_scores(backend.build(low, batch=batch), features)
    np.testing.assert_array_equal(first, repeated)
    assert not np.array_equal(first, different)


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
    training = TrainingService(
        registry=SportRegistry((schema,)),
        data=Data(),
        backend=backend,
        models=Models(),
    )
    batch = BatchService(training=training)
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


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("l2", [0.0, 0.01])
def test_direct_batch_training_matches_fit(batch: bool, l2: float) -> None:
    backend = KerasBackend()
    spec = replace(_spec(), l2=l2)
    direct = backend.build(spec, batch=batch)
    reference = backend.build(spec, batch=batch)
    features = np.random.default_rng(42).random((67, 2), dtype=np.float32)
    labels = np.arange(len(features), dtype=np.int64) % 3
    for epoch in range(3):
        order = np.random.default_rng(epoch).permutation(len(features))
        x, y = features[order], labels[order]
        reference_loss = reference.model.fit(
            x, y, epochs=1, batch_size=len(x), shuffle=False, verbose=0
        ).history["loss"][0]
        direct_loss = backend.train_one_epoch(direct, x, y).loss
        assert direct_loss == pytest.approx(reference_loss, rel=1e-5, abs=1e-6)
        expected = reference.model.predict(features, verbose=0)
        np.testing.assert_allclose(
            backend.predict_scores(direct, features), expected, rtol=1e-5, atol=1e-6
        )


def test_direct_operations_do_not_use_fit_or_predict(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = KerasBackend()
    handle = backend.build(_spec(), batch=True)

    def forbidden(*args, **kwargs):
        pytest.fail("fit and predict must not be used by the adapter")

    monkeypatch.setattr(handle.model, "fit", forbidden)
    monkeypatch.setattr(handle.model, "predict", forbidden)
    features = np.asarray([[0.0, 1.0], [1.0, 0.0]], dtype=np.float32)
    labels = np.asarray([0, 1], dtype=np.int64)
    assert np.isfinite(backend.train_one_epoch(handle, features, labels).loss)
    assert backend.predict_scores(handle, features).shape == (2, 3)


@pytest.mark.skipif(sys.platform != "darwin", reason="Mach ports are macOS-specific")
def test_repeated_training_and_inference_do_not_accumulate_mach_ports() -> None:
    program = textwrap.dedent(
        """
        import ctypes
        import numpy as np
        from sportsneurd.adapters.keras_backend import KerasBackend
        from sportsneurd.domain.models import ModelSpec

        lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
        task = ctypes.c_uint.in_dll(lib, "mach_task_self_").value

        def ports():
            names = ctypes.POINTER(ctypes.c_uint)()
            types = ctypes.POINTER(ctypes.c_uint)()
            count, type_count = ctypes.c_uint(), ctypes.c_uint()
            result = lib.mach_port_names(
                ctypes.c_uint(task), ctypes.byref(names), ctypes.byref(count),
                ctypes.byref(types), ctypes.byref(type_count),
            )
            if result:
                raise RuntimeError(f"mach_port_names failed: {result}")
            try:
                return count.value
            finally:
                for pointer, size in ((names, count.value), (types, type_count.value)):
                    result = lib.mach_vm_deallocate(
                        ctypes.c_uint(task),
                        ctypes.c_uint64(ctypes.cast(pointer, ctypes.c_void_p).value),
                        ctypes.c_uint64(size * ctypes.sizeof(ctypes.c_uint)),
                    )
                    if result:
                        raise RuntimeError(f"mach_vm_deallocate failed: {result}")

        spec = ModelSpec((2, 4, 3), (0, 1, 2), "RELU", "SOFTMAX",
                         "SPARSE_MCXENT", "ADAM", "XAVIER_UNIFORM", 0.01, 0.0, 42)
        backend = KerasBackend()
        handle = backend.build(spec, batch=True)
        x = np.ones((100, 2), dtype=np.float32)
        y = np.arange(100, dtype=np.int64) % 3
        for _ in range(3):
            backend.train_one_epoch(handle, x, y)
            backend.predict_scores(handle, x)
        before = ports()
        for _ in range(25):
            backend.train_one_epoch(handle, x, y)
            backend.predict_scores(handle, x)
        after = ports()
        assert after - before <= 12, f"Mach ports grew from {before} to {after}"
        """
    )
    subprocess.run(
        [sys.executable, "-c", program],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_loaded_models_are_not_compiled(tmp_path: Path) -> None:
    backend = KerasBackend()
    spec = _spec()
    path = tmp_path / "model.keras"
    backend.save(backend.build(spec), path)
    loaded = backend.load(path, spec)
    assert loaded.model.compiled is False  # type: ignore[attr-defined]


def test_repeated_model_loads_do_not_grow_memory(tmp_path: Path) -> None:
    program = textwrap.dedent(
        f"""
        import gc, os, subprocess
        from pathlib import Path
        from sportsneurd.adapters.keras_backend import KerasBackend
        from sportsneurd.domain.models import ModelSpec

        def rss_mib():
            out = subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())])
            return int(out) / 1024

        spec = ModelSpec((40, 64, 32, 7), tuple(range(7)), "RELU", "SOFTMAX",
                         "SPARSE_MCXENT", "ADAM", "XAVIER_UNIFORM", 0.01, 0.0, 1)
        backend = KerasBackend()
        path = Path({str(tmp_path / "model.keras")!r})
        backend.save(backend.build(spec), path)
        for _ in range(100):
            backend.load(path, spec)
        gc.collect()
        before = rss_mib()
        for _ in range(150):
            backend.load(path, spec)
        gc.collect()
        growth = rss_mib() - before
        assert growth < 6, f"RSS grew {{growth:.1f}} MiB over 150 model loads"
        """
    )
    subprocess.run(
        [sys.executable, "-c", program],
        check=True,
        capture_output=True,
        text=True,
        timeout=180,
    )
