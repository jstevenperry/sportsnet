"""Unit tests for the scheduled odds download run."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

from sportsneurd.application.odds_download import OddsDownloadResult
from sportsneurd.application.odds_scheduler import (
    OddsDownloadRun,
    odds_interval_hours_from_env,
    odds_run_times,
)
from sportsneurd.status import Outcome

CENTRAL = ZoneInfo("America/Chicago")


def at(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=CENTRAL)


class FakeOddsDownloader:
    def __init__(self, failing: set[str] | None = None) -> None:
        self.calls: list[str] = []
        self.failing = set(failing or ())

    def download(self, sport: str) -> OddsDownloadResult:
        self.calls.append(sport)
        outcome = Outcome.FAILED if sport in self.failing else Outcome.COMPLETED
        return OddsDownloadResult("job", sport, outcome, "message")


def test_odds_run_downloads_every_sport_and_reports_done() -> None:
    downloader = FakeOddsDownloader()

    done = OddsDownloadRun(downloader, ["NBA", "NFL"])(at(2026, 12, 21, 6, 0))

    assert done is True
    assert downloader.calls == ["NBA", "NFL"]


def test_odds_run_reports_not_done_when_a_sport_fails() -> None:
    downloader = FakeOddsDownloader(failing={"NFL"})
    run = OddsDownloadRun(downloader, ["NBA", "NFL"])

    assert run(at(2026, 12, 21, 6, 0)) is False

    downloader.failing.clear()
    assert run(at(2026, 12, 21, 6, 15)) is True
    assert downloader.calls == ["NBA", "NFL", "NBA", "NFL"]


def test_odds_run_times_start_at_six_and_repeat_every_interval_until_midnight() -> None:
    assert odds_run_times(4) == (
        time(6, 0),
        time(10, 0),
        time(14, 0),
        time(18, 0),
        time(22, 0),
    )


def test_odds_run_times_with_an_interval_of_eighteen_hours_runs_only_at_six() -> None:
    assert odds_run_times(18) == (time(6, 0),)


def test_odds_interval_defaults_to_four_hours() -> None:
    assert odds_interval_hours_from_env({}) == 4


def test_odds_interval_is_read_from_the_sportsneurd_variable() -> None:
    environ = {"SPORTSNEURD_ODDS_INTERVAL_HOURS": "6"}

    assert odds_interval_hours_from_env(environ) == 6


def test_odds_interval_outside_one_to_eighteen_hours_is_rejected() -> None:
    for value in ("0", "19", "soon"):
        try:
            odds_interval_hours_from_env({"SPORTSNEURD_ODDS_INTERVAL_HOURS": value})
        except ValueError:
            continue
        raise AssertionError(f"{value!r} should be rejected")
