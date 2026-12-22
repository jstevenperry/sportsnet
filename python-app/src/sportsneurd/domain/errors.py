"""Typed errors shared across domain, repository, and API boundaries."""


class SportsneurdError(Exception):
    """Base class for expected application errors."""

    code = "sportsneurd_error"


class ValidationError(SportsneurdError):
    """Invalid caller input or incompatible domain data."""

    code = "validation_error"


class NotFoundError(SportsneurdError):
    """A requested persistent resource does not exist."""

    code = "not_found"


class ConflictError(SportsneurdError):
    """The request conflicts with the current process state."""

    code = "conflict"


class RepositoryError(SportsneurdError):
    """A repository operation failed."""

    code = "repository_error"


class BackendError(SportsneurdError):
    """A model backend operation failed."""

    code = "backend_error"


class TrainingCancelled(SportsneurdError):
    """A training request was cancelled at a safe epoch boundary."""

    code = "training_cancelled"


class SimulationCancelled(SportsneurdError):
    """A simulation was cancelled between networks."""

    code = "simulation_cancelled"
