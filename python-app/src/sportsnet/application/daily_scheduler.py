"""Runs daily jobs at fixed Central times, in at most one SportsNet process."""

import asyncio
import fcntl
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import IO

from sportsnet.application.odds_download import CENTRAL_TIME

logger = logging.getLogger(__name__)

RETRY_INTERVAL = timedelta(minutes=15)
LOCK_RETRY_INTERVAL_SECONDS = 60
LOCK_FILE_NAME = ".daily_scheduler.lock"


def _slot(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=CENTRAL_TIME)


def _seconds_until(now: datetime, wake: datetime) -> float:
    return wake.timestamp() - now.timestamp()


class SchedulerLock:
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


@dataclass
class DailyJob:
    """A job that runs once a day at ``at``.

    ``run`` returns True when the job is done for the day. It returns False to
    retry in 15 minutes. An exception counts as done, so a failing job never
    repeats within the same day.
    """

    name: str
    at: time
    run: Callable[[datetime], bool]

    def __post_init__(self) -> None:
        self._completed_for: date | None = None

    def advance(self, now: datetime) -> datetime:
        """Run the job if it is due, and return the next time it needs attention."""
        slot = _slot(now.date(), self.at)
        if now < slot:
            return slot
        today = now.date()
        if self._completed_for != today and self._run_once(now):
            self._completed_for = today
        next_slot = _slot(today + timedelta(days=1), self.at)
        if self._completed_for == today:
            return next_slot
        return min(now + RETRY_INTERVAL, next_slot)

    def _run_once(self, now: datetime) -> bool:
        try:
            return self.run(now)
        except Exception as error:
            logger.error("scheduled job %s failed: %s", self.name, error)
            return True


class DailyScheduler:
    def __init__(
        self,
        *,
        jobs: Sequence[DailyJob],
        lock: SchedulerLock,
        clock: Callable[[], datetime] = lambda: datetime.now(CENTRAL_TIME),
    ) -> None:
        self._jobs = sorted(jobs, key=lambda job: job.at)
        self._lock = lock
        self._clock = clock

    def step(self, now: datetime) -> datetime:
        """Run every due job, in time order, and return the next wake time."""
        now = now.astimezone(CENTRAL_TIME)
        return min(job.advance(now) for job in self._jobs)

    async def run(self) -> None:
        while not self._lock.try_acquire():
            await asyncio.sleep(LOCK_RETRY_INTERVAL_SECONDS)
        logger.info(
            "daily scheduler running jobs: %s",
            ", ".join(job.name for job in self._jobs),
        )
        try:
            while True:
                wake = await asyncio.to_thread(self.step, self._clock())
                delay = _seconds_until(self._clock(), wake)
                await asyncio.sleep(max(delay, 0.0))
        finally:
            self._lock.release()
