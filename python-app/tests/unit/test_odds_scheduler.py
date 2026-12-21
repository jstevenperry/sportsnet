"""Unit tests for the daily odds download scheduler and its cross-process lock."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sportsnet.application.odds_download import OddsDownloadResult
from sportsnet.application.odds_scheduler import OddsScheduleLock, OddsScheduler
from sportsnet.status import Outcome

CENTRAL = ZoneInfo("America/Chicago")


def at(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=CENTRAL)


class FakeDownloader:
    def __init__(self, failing: set[str] | None = None) -> None:
        self.calls: list[str] = []
        self.failing = set(failing or ())

    def download(self, sport: str) -> OddsDownloadResult:
        self.calls.append(sport)
        outcome = Outcome.FAILED if sport in self.failing else Outcome.COMPLETED
        return OddsDownloadResult("job", sport, outcome, "message")


def make_scheduler(downloader: FakeDownloader, lock_path: Path) -> OddsScheduler:
    return OddsScheduler(
        downloader=downloader,
        sports=["NBA", "NFL"],
        lock=OddsScheduleLock(lock_path),
    )


def test_waits_for_six_am_central_before_downloading(tmp_path: Path) -> None:
    downloader = FakeDownloader()
    scheduler = make_scheduler(downloader, tmp_path / "lock")

    delay = scheduler.step(at(2026, 12, 21, 5, 30))

    assert downloader.calls == []
    assert delay == 30 * 60


def test_downloads_each_sport_at_six_am_then_waits_a_day(tmp_path: Path) -> None:
    downloader = FakeDownloader()
    scheduler = make_scheduler(downloader, tmp_path / "lock")

    delay = scheduler.step(at(2026, 12, 21, 6, 0))

    assert downloader.calls == ["NBA", "NFL"]
    assert delay == 24 * 3600


def test_does_not_download_again_later_the_same_day(tmp_path: Path) -> None:
    downloader = FakeDownloader()
    scheduler = make_scheduler(downloader, tmp_path / "lock")

    scheduler.step(at(2026, 12, 21, 6, 0))
    scheduler.step(at(2026, 12, 21, 9, 0))

    assert downloader.calls == ["NBA", "NFL"]


def test_retries_a_failed_sport_every_fifteen_minutes(tmp_path: Path) -> None:
    downloader = FakeDownloader(failing={"NFL"})
    scheduler = make_scheduler(downloader, tmp_path / "lock")

    delay = scheduler.step(at(2026, 12, 21, 6, 0))
    assert delay == 15 * 60

    downloader.failing.clear()
    scheduler.step(at(2026, 12, 21, 6, 15))
    scheduler.step(at(2026, 12, 21, 7, 0))

    assert downloader.calls == ["NBA", "NFL", "NBA", "NFL"]


def test_downloads_again_on_the_next_day(tmp_path: Path) -> None:
    downloader = FakeDownloader()
    scheduler = make_scheduler(downloader, tmp_path / "lock")

    scheduler.step(at(2026, 12, 21, 6, 0))
    scheduler.step(at(2026, 12, 22, 6, 0))

    assert downloader.calls == ["NBA", "NFL", "NBA", "NFL"]


def test_next_slot_is_six_am_local_across_daylight_saving_change(
    tmp_path: Path,
) -> None:
    scheduler = make_scheduler(FakeDownloader(), tmp_path / "lock")

    delay = scheduler.step(at(2026, 3, 7, 6, 0))

    assert delay == 23 * 3600


def test_only_one_lock_holder_at_a_time(tmp_path: Path) -> None:
    first = OddsScheduleLock(tmp_path / "lock")
    second = OddsScheduleLock(tmp_path / "lock")

    assert first.try_acquire()
    assert not second.try_acquire()
    first.release()
    assert second.try_acquire()
    second.release()
