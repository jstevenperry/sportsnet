"""The scheduled daily odds download, for each configured sport."""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime, time
from typing import Protocol

from sportsneurd.application.odds_download import OddsDownloadResult
from sportsneurd.status import Outcome

logger = logging.getLogger(__name__)

ODDS_FIRST_RUN = time(6, 0)
ODDS_INTERVAL_ENV = "SPORTSNEURD_ODDS_INTERVAL_HOURS"
DEFAULT_ODDS_INTERVAL_HOURS = 4
MIN_ODDS_INTERVAL_HOURS = 1
MAX_ODDS_INTERVAL_HOURS = 18


def odds_interval_hours_from_env(environ: Mapping[str, str]) -> int:
    raw = environ.get(ODDS_INTERVAL_ENV)
    if raw is None or raw.strip() == "":
        return DEFAULT_ODDS_INTERVAL_HOURS
    try:
        hours = int(raw)
    except ValueError as error:
        raise ValueError(
            f"{ODDS_INTERVAL_ENV} must be an integer hour count"
        ) from error
    if not MIN_ODDS_INTERVAL_HOURS <= hours <= MAX_ODDS_INTERVAL_HOURS:
        raise ValueError(
            f"{ODDS_INTERVAL_ENV} must be between {MIN_ODDS_INTERVAL_HOURS} and "
            f"{MAX_ODDS_INTERVAL_HOURS}, got {hours}"
        )
    return hours


def odds_run_times(interval_hours: int) -> tuple[time, ...]:
    """The daily odds run times: 06:00, then every interval, before midnight."""
    return tuple(
        time(hour, 0) for hour in range(ODDS_FIRST_RUN.hour, 24, interval_hours)
    )


class OddsDownloader(Protocol):
    def download(self, sport: str) -> OddsDownloadResult: ...


class OddsDownloadRun:
    """Downloads odds for every sport. Returns False if any sport failed, so the job
    retries."""

    def __init__(self, downloader: OddsDownloader, sports: Sequence[str]) -> None:
        self._downloader = downloader
        self._sports = tuple(sports)

    def __call__(self, now: datetime) -> bool:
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
