"""Builds the per-process dependencies used by parallel tournament simulations."""

from pathlib import Path

from sportsneurd.adapters.keras_backend import KerasBackend
from sportsneurd.adapters.model_repository import FilesystemModelRepository


def build_simulation_dependencies(model_root: Path):
    """Runs once in each spawned worker process. Keep it at module level to pickle."""
    backend = KerasBackend()
    return FilesystemModelRepository(model_root, backend), backend
