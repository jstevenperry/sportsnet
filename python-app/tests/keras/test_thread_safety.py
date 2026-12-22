from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from sportsneurd.adapters.keras_backend import KerasBackend, ModelSpec

pytestmark = pytest.mark.keras

NETWORKS = 6
ROUNDS = 5
WORKERS = 4
GAMES = 70
WIDTH = 40
CLASSES = 7


def _spec(seed: int) -> ModelSpec:
    return ModelSpec(
        layout=(WIDTH, 64, 32, CLASSES),
        output_classes=tuple(range(CLASSES)),
        hidden_activation="RELU",
        output_activation="SOFTMAX",
        loss="SPARSE_MCXENT",
        optimizer="ADAM",
        initializer="XAVIER_UNIFORM",
        learning_rate=0.01,
        l2=0.0,
        seed=seed,
    )


def test_concurrent_predictions_match_sequential_exactly(tmp_path: Path) -> None:
    builder = KerasBackend(deterministic=True)
    specs = [_spec(seed) for seed in range(NETWORKS)]
    paths = []
    for index, spec in enumerate(specs):
        path = tmp_path / f"net{index}.keras"
        builder.save(builder.build(spec), path)
        paths.append(path)

    backend = KerasBackend(deterministic=True)
    handles = [backend.load(path, spec) for path, spec in zip(paths, specs)]
    features = np.random.default_rng(7).uniform(0.0, 1.0, (GAMES, WIDTH))

    baseline = [backend.predict_scores(handle, features) for handle in handles]

    failures: list[str] = []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for round_index in range(ROUNDS):
            order = list(range(NETWORKS))
            order = order[round_index % NETWORKS :] + order[: round_index % NETWORKS]
            futures = {
                index: pool.submit(backend.predict_scores, handles[index], features)
                for index in order
            }
            for index, future in futures.items():
                result = future.result()
                if not np.array_equal(result, baseline[index]):
                    failures.append(f"round {round_index} network {index} differs")

    assert failures == []
