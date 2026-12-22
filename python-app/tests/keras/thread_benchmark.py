"""Timing probe: sequential vs threaded predict_scores across networks.

Run manually; not collected by pytest.
    python -m tests.keras.thread_benchmark
"""

import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from sportsneurd.adapters.keras_backend import KerasBackend, ModelSpec

NETWORKS = 12
GAMES = 32000
WIDTH = 40
CLASSES = 7
REPEATS = 3
WORKER_COUNTS = (1, 2, 4, 8)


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


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    builder = KerasBackend(deterministic=True)
    specs = [_spec(seed) for seed in range(NETWORKS)]
    paths = []
    for index, spec in enumerate(specs):
        path = tmp / f"net{index}.keras"
        builder.save(builder.build(spec), path)
        paths.append(path)

    backend = KerasBackend(deterministic=True)
    handles = [backend.load(path, spec) for path, spec in zip(paths, specs)]
    features = np.random.default_rng(7).uniform(0.0, 1.0, (GAMES, WIDTH))
    baseline = [backend.predict_scores(handle, features) for handle in handles]

    for workers in WORKER_COUNTS:
        timings = []
        for _ in range(REPEATS):
            start = time.perf_counter()
            if workers == 1:
                results = [backend.predict_scores(h, features) for h in handles]
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [
                        pool.submit(backend.predict_scores, h, features)
                        for h in handles
                    ]
                    results = [f.result() for f in futures]
            timings.append(time.perf_counter() - start)
            assert all(
                np.array_equal(r, b) for r, b in zip(results, baseline)
            ), f"mismatch with {workers} workers"
        print(f"workers={workers}: best {min(timings):.3f}s over {REPEATS} runs")


if __name__ == "__main__":
    main()
