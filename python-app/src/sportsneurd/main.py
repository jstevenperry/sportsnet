"""FastAPI application factory and Uvicorn entry point."""

import asyncio
import contextlib
import functools
import logging
import os
import signal
import tempfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import BackgroundTasks, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from sportsneurd.adapters.balldontlie import RequestThrottle, request_interval_from_env
from sportsneurd.adapters.filesystem_resources import FilesystemDatasetProvider
from sportsneurd.adapters.keras_backend import KerasBackend
from sportsneurd.adapters.model_repository import FilesystemModelRepository
from sportsneurd.api.admin import create_admin_router, create_odds_router
from sportsneurd.api.cfb import create_sport_router as create_cfb_router
from sportsneurd.api.common import install_error_handlers
from sportsneurd.api.mlb import create_sport_router as create_mlb_router
from sportsneurd.api.nba import create_sport_router as create_nba_router
from sportsneurd.api.ncaabb import create_sport_router as create_ncaabb_router
from sportsneurd.api.nfl import create_sport_router as create_nfl_router
from sportsneurd.application.batch import BatchService
from sportsneurd.application.daily_scheduler import (
    LOCK_FILE_NAME,
    DailyJob,
    DailyScheduler,
    SchedulerLock,
    SlotJob,
)
from sportsneurd.application.data_download import DownloadService
from sportsneurd.application.dependencies import ApplicationDependencies
from sportsneurd.application.download_scheduler import (
    DOWNLOAD_RUN_TIME,
    SeasonDownloadRun,
    latest_season_year,
)
from sportsneurd.application.evaluation import EvaluationService
from sportsneurd.application.odds_download import OddsDownloadService
from sportsneurd.application.odds_scheduler import (
    OddsDownloadRun,
    odds_interval_hours_from_env,
    odds_run_times,
)
from sportsneurd.application.predictions import predictions_source
from sportsneurd.application.simulation_workers import build_simulation_dependencies
from sportsneurd.application.tournament import TournamentService
from sportsneurd.application.training import TrainingService
from sportsneurd.config import AppSettings
from sportsneurd.domain.errors import ConflictError
from sportsneurd.ports import NoFreePortError, bind_first_free_port
from sportsneurd.sports.cfb.module import CFB
from sportsneurd.sports.mlb.module import MLB
from sportsneurd.sports.nba.csv_repository import canonicalize_team
from sportsneurd.sports.nba.module import NBA
from sportsneurd.sports.ncaabb.module import NCAABB
from sportsneurd.sports.nfl.module import NFL
from sportsneurd.sports.registry import SportRegistry
from sportsneurd.status import process_status

logger = logging.getLogger(__name__)


class RequestSizeLimitMiddleware:
    def __init__(self, app: ASGIApp, *, max_request_body_bytes: int) -> None:
        self.app = app
        self.max_request_body_bytes = max_request_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            if message["type"] != "http.request":
                continue
            body.extend(message.get("body", b""))
            if len(body) > self.max_request_body_bytes:
                correlation_id = next(
                    (
                        value.decode("latin-1")
                        for key, value in scope["headers"]
                        if key.lower() == b"x-correlation-id"
                    ),
                    None,
                )
                response = JSONResponse(
                    status_code=413,
                    content={
                        "code": "request_too_large",
                        "message": "request body exceeds configured limit",
                        "correlationId": correlation_id,
                    },
                )
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        replayed = False

        async def replay_receive() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay_receive, send)


def create_app(settings: AppSettings, dependencies: ApplicationDependencies) -> FastAPI:
    _configure_training_logging(settings.training_log_level)
    _configure_access_logging(settings.access_log_level)
    settings.model_root.mkdir(parents=True, exist_ok=True)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        _verify_writable_directory(settings.model_root)
        scheduler_task = (
            asyncio.create_task(dependencies.daily_scheduler.run())
            if dependencies.daily_scheduler is not None
            else None
        )
        try:
            yield
        finally:
            if scheduler_task is not None:
                scheduler_task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await scheduler_task
            if dependencies.batch is not None:
                stopped = await asyncio.to_thread(
                    dependencies.batch.shutdown,
                    settings.shutdown_deadline_seconds,
                )
                if not stopped:
                    logger.error(
                        "batch workers did not stop within %.3f seconds",
                        settings.shutdown_deadline_seconds,
                    )

    app = FastAPI(title="Sportsneurd Python", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Networks-Used"],
    )
    app.add_middleware(
        RequestSizeLimitMiddleware,
        max_request_body_bytes=settings.max_request_body_bytes,
    )
    install_error_handlers(app)
    app.include_router(create_ncaabb_router("NCAABB", dependencies, settings))
    app.include_router(create_mlb_router("mlb", dependencies, settings))
    app.include_router(create_nfl_router("nfl", dependencies, settings))
    app.include_router(create_cfb_router("cfb", dependencies, settings))
    app.include_router(create_nba_router("nba", dependencies, settings))
    if dependencies.downloads is not None:
        app.include_router(create_admin_router(dependencies.downloads))
    if dependencies.odds is not None:
        app.include_router(create_odds_router(dependencies.odds))

    @app.get("/status")
    def status() -> dict[str, object]:
        service = dependencies.status or process_status()
        return service.snapshot().to_dict()

    @app.delete("/status/runs/{correlation_id}", status_code=204)
    def dismiss_run(correlation_id: str) -> None:
        service = dependencies.status or process_status()
        service.dismiss_run(correlation_id)

    @app.post("/status/runs/{correlation_id}/cancel", status_code=202)
    def cancel_run(correlation_id: str) -> dict[str, str]:
        batch_cancelled = dependencies.batch is not None and dependencies.batch.cancel(
            correlation_id
        )
        simulation_cancelled = dependencies.tournaments is not None and (
            dependencies.tournaments.cancel(correlation_id)
        )
        download_cancelled = dependencies.downloads is not None and (
            dependencies.downloads.cancel(correlation_id)
        )
        if not (batch_cancelled or simulation_cancelled or download_cancelled):
            raise ConflictError(
                "run is not an active batch training, simulation, or download run"
            )
        return {"status": "cancelling"}

    @app.post("/status/shutdown", status_code=202)
    def shutdown(background: BackgroundTasks) -> dict[str, str]:
        service = dependencies.status or process_status()
        if service.has_active_runs():
            raise ConflictError("cannot shut down while runs are active")
        # Send SIGINT after the response is sent, so Uvicorn stops as it does on Ctrl+C.
        background.add_task(os.kill, os.getpid(), signal.SIGINT)
        return {"status": "shutting down"}

    @app.get("/health/live")
    def liveness() -> dict[str, str]:
        return {"status": "UP"}

    @app.get("/health/ready")
    def readiness() -> JSONResponse:
        try:
            _verify_writable_directory(settings.model_root)
        except OSError as error:
            return JSONResponse(
                status_code=503,
                content={"status": "DOWN", "message": str(error)},
            )
        return JSONResponse(status_code=200, content={"status": "UP"})

    return app


def create_application() -> FastAPI:
    settings = AppSettings()
    registry = SportRegistry((NCAABB, MLB, NFL, CFB, NBA))
    backend = KerasBackend()
    status = process_status()
    models = FilesystemModelRepository(settings.model_root, backend)
    provider = FilesystemDatasetProvider(settings.resource_root, registry)
    training = TrainingService(
        registry=registry,
        data=provider,
        backend=backend,
        models=models,
        status=status,
    )
    batch = BatchService(
        training=training,
        max_workers=settings.batch_workers,
        queue_capacity=settings.batch_queue_capacity,
        max_iterations=settings.max_batch_iterations,
        status=status,
    )
    tournaments = TournamentService(
        registry=registry,
        data=provider,
        models=models,
        backend=backend,
        status=status,
        available_tournament_years=provider.available_tournament_years,
        distance_factor=settings.tournament_distance_factor,
        nfl_playoff_results=provider.load_nfl_playoff_results,
        max_workers=settings.simulation_workers,
        worker_factory=functools.partial(
            build_simulation_dependencies, settings.model_root
        ),
    )
    evaluation = EvaluationService(
        registry=registry,
        data=provider,
        models=models,
        backend=backend,
    )
    odds = OddsDownloadService(
        resource_root=settings.resource_root,
        api_key=os.environ.get("SPORTSNEURD_THEODDSAPI_KEY"),
        status=status,
    )
    downloads = DownloadService(
        resource_root=settings.resource_root,
        api_token=os.environ.get("BALLDONTLIE_API_TOKEN"),
        throttle=RequestThrottle(request_interval_from_env(os.environ)),
        status=status,
    )
    daily_jobs: list[DailyJob | SlotJob] = []
    if os.environ.get("SPORTSNEURD_THEODDSAPI_KEY"):
        daily_jobs.append(
            SlotJob(
                "odds",
                odds_run_times(odds_interval_hours_from_env(os.environ)),
                OddsDownloadRun(odds, settings.odds_schedule_sports),
            )
        )
    if os.environ.get("BALLDONTLIE_API_TOKEN"):
        daily_jobs.append(
            DailyJob(
                "season-downloads",
                DOWNLOAD_RUN_TIME,
                SeasonDownloadRun(
                    service=downloads,
                    sports=settings.download_schedule_sports,
                    latest_season=lambda sport: latest_season_year(
                        settings.resource_root, sport
                    ),
                ),
            )
        )
    daily_scheduler = (
        DailyScheduler(
            jobs=daily_jobs,
            lock=SchedulerLock(settings.resource_root / LOCK_FILE_NAME),
        )
        if daily_jobs
        else None
    )
    dependencies = ApplicationDependencies(
        registry=registry,
        training=training,
        models=models,
        batch=batch,
        tournaments=tournaments,
        evaluation=evaluation,
        available_training_years=provider.available_training_years,
        status=status,
        downloads=downloads,
        predictions=predictions_source(
            provider.data_root,
            {"NBA": canonicalize_team},
        ),
        odds=odds,
        daily_scheduler=daily_scheduler,
    )
    return create_app(settings, dependencies)


def _configure_training_logging(level: str) -> None:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("sportsneurd.application.training").setLevel(level)
    logging.getLogger("sportsneurd.application.batch").setLevel(logging.INFO)


class _AccessLogFilter(logging.Filter):
    def __init__(self, level: str) -> None:
        super().__init__()
        self.level = logging.DEBUG if level == "DEBUG" else logging.INFO

    def filter(self, record: logging.LogRecord) -> bool:
        if record.levelno == logging.INFO:
            record.levelno = logging.DEBUG
            record.levelname = "DEBUG"
        return record.levelno >= self.level


def _configure_access_logging(level: str) -> None:
    access_logger = logging.getLogger("uvicorn.access")
    # Uvicorn checks isEnabledFor(INFO) before creating its access records.
    access_logger.setLevel(logging.INFO)
    for existing in access_logger.filters[:]:
        if isinstance(existing, _AccessLogFilter):
            access_logger.removeFilter(existing)
    access_logger.addFilter(_AccessLogFilter(level))


def run() -> None:
    settings = AppSettings()
    try:
        sock = bind_first_free_port(
            settings.bind_host, settings.port_start, settings.port_end
        )
    except NoFreePortError as error:
        raise SystemExit(f"startup failed: {error}") from error
    bound_port = sock.getsockname()[1]
    process_status().bind_port(bound_port)
    # basicConfig normally runs later, in create_application; configure it first.
    logging.basicConfig(level=logging.INFO)
    logger.info("sportsneurd listening on %s:%d", settings.bind_host, bound_port)
    config = uvicorn.Config(
        "sportsneurd.main:create_application",
        factory=True,
        workers=1,
    )
    uvicorn.Server(config).run(sockets=[sock])


def _verify_writable_directory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path, prefix=".sportsneurd-ready-", delete=True
    ):
        pass
