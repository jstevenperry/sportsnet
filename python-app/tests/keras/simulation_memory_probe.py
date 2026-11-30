"""Subprocess probe: measures memory growth across back-to-back simulations.

Run by tests/keras/test_simulation_memory.py; not collected by pytest.
"""

import ctypes
import gc
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from sportsnet.adapters.keras_backend import KerasBackend
from sportsnet.adapters.model_repository import FilesystemModelRepository
from sportsnet.adapters.sqlite_store import SQLiteEventStore
from sportsnet.application.management import ManagementService
from sportsnet.application.tournament import TournamentPlugin, TournamentService
from sportsnet.domain.metrics import ClassificationMetrics
from sportsnet.domain.models import ModelSpec, SeasonData
from sportsnet.domain.preprocessing import Preprocessor
from sportsnet.domain.schemas import SportSchema
from sportsnet.sports.registry import SportRegistry

WIDTH, CLASSES, TEAMS = 40, 7, 68


def ports():
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    task = ctypes.c_uint.in_dll(lib, "mach_task_self_").value
    names = ctypes.POINTER(ctypes.c_uint)()
    nc = ctypes.c_uint()
    types = ctypes.POINTER(ctypes.c_uint)()
    tc = ctypes.c_uint()
    lib.mach_port_names(
        task,
        ctypes.byref(names),
        ctypes.byref(nc),
        ctypes.byref(types),
        ctypes.byref(tc),
    )
    return nc.value


nets, runs = int(sys.argv[1]), int(sys.argv[2])
tmp = Path(tempfile.mkdtemp())
schema = SportSchema(
    sport_id="synthetic",
    display_name="S",
    feature_schema_version="v1",
    feature_names=tuple(f"f{i}" for i in range(WIDTH)),
    output_classes=tuple(range(CLASSES)),
    season_years=(2020, 2021, 2024),
    training_years=(2020, 2021),
)
backend = KerasBackend()
repo = FilesystemModelRepository(tmp / "Networks", backend)
spec = ModelSpec(
    (WIDTH, 64, 32, CLASSES),
    tuple(range(CLASSES)),
    "RELU",
    "SOFTMAX",
    "SPARSE_MCXENT",
    "ADAM",
    "XAVIER_UNIFORM",
    0.01,
    0.0,
    1,
)
rng = np.random.default_rng(0)
rows = rng.normal(size=(50, WIDTH)).tolist()
pre = Preprocessor.fit(rows, "NORMALIZER_STANDARDIZE")
ids = []
for i in range(nets):
    s = ModelSpec(
        *(
            spec.layout,
            spec.output_classes,
            spec.hidden_activation,
            spec.output_activation,
            spec.loss,
            spec.optimizer,
            spec.initializer,
            spec.learning_rate,
            spec.l2,
            i,
        )
    )
    handle = backend.build(s)
    mid = f"m{i:03d}"
    repo.persist_model(
        model_id=mid,
        sport="synthetic",
        schema=schema,
        model=handle,
        model_spec=s,
        preprocessor=pre,
        metrics=ClassificationMetrics(
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            tuple(tuple(int(r == c) for c in range(CLASSES)) for r in range(CLASSES)),
            tuple(range(CLASSES)),
        ),
        training_years=(2020,),
        evaluation_years=(2021,),
        seed=i,
        normalizer="NORMALIZER_STANDARDIZE",
        stop_reason="max_network_error_reached",
        threshold=0.0,
        epochs=1,
        algorithm="DEFAULT",
        max_network_error=0.1,
        max_epochs=1,
        evaluation_interval=1,
        shuffle=False,
        elapsed_time_millis=1,
        correlation_id="c",
        probe_features=np.zeros((1, WIDTH)),
        training_error=0.0,
        training_metrics=ClassificationMetrics(
            1.0,
            1.0,
            1.0,
            1.0,
            1.0,
            tuple(tuple(int(r == c) for c in range(CLASSES)) for r in range(CLASSES)),
            tuple(range(CLASSES)),
        ),
    )
    ids.append(mid)
    del handle


class Data:
    def load_tournament_season(self, sport, year):
        r = np.random.default_rng(1)
        return {
            f"Team{i:02d}": SeasonData(
                sport, year, f"Team{i:02d}", tuple(r.normal(size=WIDTH))
            )
            for i in range(TEAMS)
        }


svc = TournamentService(
    registry=SportRegistry((schema,)),
    data=Data(),
    models=repo,
    backend=backend,
    management=ManagementService(SQLiteEventStore(tmp / "e.sqlite")),
    plugins=(TournamentPlugin("synthetic", 2024, "t", "TEAM_RANKING"),),
)


def snap():
    gc.collect()
    return int(
        subprocess.check_output(["ps", "-o", "rss=", "-p", str(os.getpid())])
    ) / 1024, ports()


for _ in range(2):
    svc.run("synthetic", {"networkIds": ids, "tournamentYear": 2024})
base = snap()
for _ in range(runs):
    svc.run("synthetic", {"networkIds": ids, "tournamentYear": 2024})
final = snap()
print(f"RSS_GROWTH_MIB={final[0] - base[0]:.2f} PORT_GROWTH={final[1] - base[1]}")
