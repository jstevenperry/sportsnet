"""Runs the daily odds download at 06:00 Central, in at most one SportsNet process."""

import asyncio
import fcntl
import logging
from collections.abc import Callable, Sequence
from datetime import datetime, time, timedelta
from pathlib import Path
from typing import IO, Protocol

from sportsnet.application.odds_download import (
    CENTRAL_TIME,
    OddsDownloadResult,
)
from sportsnet.status import Outcome

logger = logging.getLogger(__name__)

ODDS_RUN_TIME = time(6, 0)
RETRY_INTERVAL_SECONDS = 15 * 60
LOCK_RETRY_INTERVAL_SECONDS = 60
LOCK_FILE_NAME = ".odds_scheduler.lock"


class OddsDownloader(Protocol):
    def download(self, sport: str) -> OddsDownloadResult: ...


def _slot_for(day: datetime) -> datetime:
    return datetime.combine(day.date(), ODDS_RUN_TIME, tzinfo=CENTRAL_TIME)


class OddsScheduleLock:
    """An exclusive OS file lock, released automatically when the process exits."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file: IO[str] | None = None

    def try_acquire(self) -> bool:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        handle = self._path.open("a")
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.close()
            return False
        self._file = handle
        return True

    def release(self) -> None:
        if self._file is None:
            return
        fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
        self._file.close()
        self._file = None


def _seconds_between(start: datetime, end: datetime) -> float:
    return end.timestamp() - start.timestamp()


class OddsScheduler:
    def __init__(
        self,
        *,
        downloader: OddsDownloader,
        sports: Sequence[str],
        lock: OddsScheduleLock,
        clock: Callable[[], datetime] = lambda: datetime.now(CENTRAL_TIME),
    ) -> None:
        self._downloader = downloader
        self._sports = tuple(sports)
        self._lock = lock
        self._clock = clock
        self._completed_for: datetime | None = None

    def step(self, now: datetime) -> float:
        """Download due odds; return seconds until the next check."""
        now = now.astimezone(CENTRAL_TIME)
        slot = _slot_for(now)
        if now < slot:
            return _seconds_between(now, slot)
        today = now.date()
        if self._completed_for != today and self._download_all():
            self._completed_for = today
        next_slot = _slot_for(now + timedelta(days=1))
        if self._completed_for == today:
            return _seconds_between(now, next_slot)
        return min(RETRY_INTERVAL_SECONDS, _seconds_between(now, next_slot))

    def _download_all(self) -> bool:
        all_completed = True
        for sport in self._sports:
            try:
                result = self._downloader.download(sport)
            except Exception as error:
                logger.error(
                    "scheduled odds download failed sport=%s error=%s", sport, error
                )
                all_completed = False
                continue
            if result.outcome is not Outcome.COMPLETED:
                logger.warning(
                    "scheduled odds download sport=%s: %s", sport, result.message
                )
                all_completed = False
        return all_completed

    async def run(self) -> None:
        while not self._lock.try_acquire():
            await asyncio.sleep(LOCK_RETRY_INTERVAL_SECONDS)
        logger.info(
            "odds scheduler running for %s at 06:00 CT", ", ".join(self._sports)
        )
        try:
            while True:
                delay = await asyncio.to_thread(self.step, self._clock())
                await asyncio.sleep(delay)
        finally:
            self._lock.release()
