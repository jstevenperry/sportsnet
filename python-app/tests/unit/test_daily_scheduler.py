"""Unit tests for the daily scheduler, its jobs, and its cross-process lock."""

from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from sportsneurd.application.daily_scheduler import (
    DailyJob,
    DailyScheduler,
    SchedulerLock,
    SlotJob,
)

CENTRAL = ZoneInfo("America/Chicago")


def at(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=CENTRAL)


class RecordingRun:
    def __init__(self, result: bool = True) -> None:
        self.calls: list[datetime] = []
        self.result = result

    def __call__(self, now: datetime) -> bool:
        self.calls.append(now)
        return self.result


def make_scheduler(tmp_path: Path, *jobs: DailyJob) -> DailyScheduler:
    return DailyScheduler(jobs=list(jobs), lock=SchedulerLock(tmp_path / "lock"))


def test_waits_until_the_job_time_before_running(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), run))

    wake = scheduler.step(at(2026, 12, 21, 5, 30))

    assert run.calls == []
    assert wake == at(2026, 12, 21, 6, 0)


def test_runs_once_at_the_job_time_then_waits_for_the_next_day(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), run))

    wake = scheduler.step(at(2026, 12, 21, 6, 0))

    assert run.calls == [at(2026, 12, 21, 6, 0)]
    assert wake == at(2026, 12, 22, 6, 0)


def test_a_process_started_after_the_job_time_skips_todays_run(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), run))

    wake = scheduler.step(at(2026, 12, 21, 9, 0))

    assert run.calls == []
    assert wake == at(2026, 12, 22, 6, 0)


def test_does_not_run_again_later_the_same_day(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), run))

    scheduler.step(at(2026, 12, 21, 6, 0))
    scheduler.step(at(2026, 12, 21, 9, 0))

    assert len(run.calls) == 1


def test_retries_fifteen_minutes_later_when_the_run_reports_not_done(
    tmp_path: Path,
) -> None:
    run = RecordingRun(result=False)
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), run))

    wake = scheduler.step(at(2026, 12, 21, 6, 0))
    assert wake == at(2026, 12, 21, 6, 15)

    run.result = True
    wake = scheduler.step(at(2026, 12, 21, 6, 15))

    assert len(run.calls) == 2
    assert wake == at(2026, 12, 22, 6, 0)


def test_an_exception_counts_as_done_for_the_day(tmp_path: Path) -> None:
    calls: list[datetime] = []

    def failing(now: datetime) -> bool:
        calls.append(now)
        raise RuntimeError("boom")

    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), failing))

    wake = scheduler.step(at(2026, 12, 21, 6, 0))
    scheduler.step(at(2026, 12, 21, 7, 0))

    assert len(calls) == 1
    assert wake == at(2026, 12, 22, 6, 0)


def test_jobs_run_at_their_own_times_in_one_loop(tmp_path: Path) -> None:
    odds = RecordingRun()
    downloads = RecordingRun()
    scheduler = make_scheduler(
        tmp_path,
        DailyJob("odds", time(6, 0), odds),
        DailyJob("downloads", time(6, 30), downloads),
    )

    wake = scheduler.step(at(2026, 12, 21, 6, 0))
    assert wake == at(2026, 12, 21, 6, 30)
    assert len(odds.calls) == 1
    assert downloads.calls == []

    wake = scheduler.step(at(2026, 12, 21, 6, 30))
    assert len(downloads.calls) == 1
    assert wake == at(2026, 12, 22, 6, 0)


def test_next_slot_spans_the_daylight_saving_change(tmp_path: Path) -> None:
    scheduler = make_scheduler(tmp_path, DailyJob("odds", time(6, 0), RecordingRun()))

    wake = scheduler.step(at(2026, 3, 7, 6, 0))

    assert wake.timestamp() - at(2026, 3, 7, 6, 0).timestamp() == 23 * 3600


def test_only_one_lock_holder_at_a_time(tmp_path: Path) -> None:
    first = SchedulerLock(tmp_path / "lock")
    second = SchedulerLock(tmp_path / "lock")

    assert first.try_acquire()
    assert not second.try_acquire()
    first.release()
    assert second.try_acquire()
    second.release()


def slot_job(run: RecordingRun) -> SlotJob:
    return SlotJob("odds", (time(6, 0), time(10, 0), time(14, 0)), run)


def test_slot_job_runs_at_each_slot_and_waits_for_the_next(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, slot_job(run))

    assert scheduler.step(at(2026, 12, 21, 6, 0)) == at(2026, 12, 21, 10, 0)
    assert scheduler.step(at(2026, 12, 21, 10, 0)) == at(2026, 12, 21, 14, 0)

    assert run.calls == [at(2026, 12, 21, 6, 0), at(2026, 12, 21, 10, 0)]


def test_slot_job_waits_for_the_next_slot_after_a_failed_run(tmp_path: Path) -> None:
    run = RecordingRun(result=False)
    scheduler = make_scheduler(tmp_path, slot_job(run))

    wake = scheduler.step(at(2026, 12, 21, 6, 0))

    assert wake == at(2026, 12, 21, 10, 0)
    assert run.calls == [at(2026, 12, 21, 6, 0)]


def test_slot_job_started_after_a_slot_skips_it(tmp_path: Path) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, slot_job(run))

    wake = scheduler.step(at(2026, 12, 21, 11, 0))

    assert run.calls == []
    assert wake == at(2026, 12, 21, 14, 0)


def test_slot_job_after_the_last_slot_waits_for_the_first_slot_tomorrow(
    tmp_path: Path,
) -> None:
    run = RecordingRun()
    scheduler = make_scheduler(tmp_path, slot_job(run))

    wake = scheduler.step(at(2026, 12, 21, 14, 1))

    assert wake == at(2026, 12, 22, 6, 0)
