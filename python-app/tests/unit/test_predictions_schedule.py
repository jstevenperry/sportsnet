import json
import os
from datetime import date, datetime
from pathlib import Path

import pytest

from sportsnet.application.predictions import load_schedule
from sportsnet.domain.errors import ValidationError


def _game(game_id, day, home, away, status="final", home_score=100, away_score=90):
    return {
        "id": game_id,
        "date": day,
        "status_state": status,
        "home_team": {"full_name": home, "abbreviation": home[:3].upper()},
        "visitor_team": {"full_name": away, "abbreviation": away[:3].upper()},
        "home_team_score": home_score if status == "final" else 0,
        "visitor_team_score": away_score if status == "final" else 0,
    }


def _write_season(root: Path, year: int, files: dict[str, list[dict]]) -> Path:
    directory = root / str(year)
    directory.mkdir(parents=True)
    for abbreviation, games in files.items():
        (directory / f"games_{abbreviation}.json").write_text(
            json.dumps({"data": games}), encoding="utf-8"
        )
    return directory


def _touch_csv(directory: Path, day: date) -> None:
    csv = directory / "Team-Offense.csv"
    csv.write_text("x", encoding="utf-8")
    stamp = datetime(day.year, day.month, day.day, 12).timestamp()
    os.utime(csv, (stamp, stamp))


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    root = tmp_path / "data"
    root.mkdir()
    return root


def _season_2026(data_root: Path) -> Path:
    shared = [
        _game(1, "2026-10-21", "New Jersey Nets", "Boston Celtics"),
        _game(2, "2026-10-25", "Boston Celtics", "Miami Heat"),
        _game(3, "2026-11-01", "Boston Celtics", "Chicago Bulls", status="scheduled"),
        _game(4, "2026-12-01", "Miami Heat", "Boston Celtics", status="scheduled"),
    ]
    directory = _write_season(
        data_root,
        2026,
        {"BOS": shared, "MIA": shared[1:2] + shared[3:4]},
    )
    return directory


def test_selects_latest_season_that_has_started(data_root: Path) -> None:
    _write_season(data_root, 2025, {"BOS": [_game(9, "2025-10-22", "A", "B")]})
    _season_2026(data_root)

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    assert schedule["tournamentYear"] == 2026


def test_off_season_keeps_the_completed_season(data_root: Path) -> None:
    _write_season(data_root, 2025, {"BOS": [_game(9, "2025-10-22", "A", "B")]})
    _season_2026(data_root)

    schedule = load_schedule(data_root, date(2027, 6, 1), 7)

    assert schedule["tournamentYear"] == 2026


def test_no_started_season_is_a_validation_error(data_root: Path) -> None:
    _season_2026(data_root)

    with pytest.raises(ValidationError):
        load_schedule(data_root, date(2026, 1, 1), 7)


def test_lookback_reaching_before_season_start_is_rejected(data_root: Path) -> None:
    _season_2026(data_root)

    with pytest.raises(ValidationError):
        load_schedule(data_root, date(2026, 10, 25), 7)


def test_lookback_on_season_start_is_accepted(data_root: Path) -> None:
    _season_2026(data_root)

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    assert schedule["windowStart"] == "2026-10-21"


def test_recent_final_games_and_upcoming_games_are_split(data_root: Path) -> None:
    _season_2026(data_root)

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    assert [game["id"] for game in schedule["recent"]] == [1, 2]
    assert [game["id"] for game in schedule["upcoming"]] == [3, 4]


def test_unplayed_game_dated_before_today_is_upcoming(data_root: Path) -> None:
    _write_season(
        data_root,
        2026,
        {
            "BOS": [
                _game(1, "2026-10-21", "New Jersey Nets", "Boston Celtics"),
                _game(
                    5,
                    "2026-10-23",
                    "Boston Celtics",
                    "Chicago Bulls",
                    status="scheduled",
                ),
            ]
        },
    )

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    assert [game["id"] for game in schedule["recent"]] == [1]
    assert [game["id"] for game in schedule["upcoming"]] == [5]


def test_games_are_deduplicated_across_team_files(data_root: Path) -> None:
    _season_2026(data_root)

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    ids = [game["id"] for game in schedule["recent"] + schedule["upcoming"]]
    assert sorted(ids) == [1, 2, 3, 4]


def test_team_names_are_canonicalized(data_root: Path) -> None:
    _season_2026(data_root)

    schedule = load_schedule(
        data_root,
        date(2026, 10, 28),
        7,
        canonical_team=lambda name: "Brooklyn Nets"
        if name == "New Jersey Nets"
        else name,
    )

    assert schedule["recent"][0]["homeTeam"] == "Brooklyn Nets"


def test_csv_newer_than_game_flags_recent_game_invalid(data_root: Path) -> None:
    directory = _season_2026(data_root)
    _touch_csv(directory, date(2026, 10, 27))

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    flags = {game["id"]: game["invalid"] for game in schedule["recent"]}
    assert flags == {1: True, 2: True}


def test_csv_not_newer_than_game_is_valid(data_root: Path) -> None:
    directory = _season_2026(data_root)
    _touch_csv(directory, date(2026, 10, 21))

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    flags = {game["id"]: game["invalid"] for game in schedule["recent"]}
    assert flags == {1: False, 2: False}


def test_schedule_reports_csv_and_bdl_data_dates(data_root: Path) -> None:
    directory = _season_2026(data_root)
    _touch_csv(directory, date(2026, 10, 27))
    for path in directory.glob("games_*.json"):
        stamp = datetime(2026, 10, 28, 12).timestamp()
        os.utime(path, (stamp, stamp))

    schedule = load_schedule(data_root, date(2026, 10, 28), 7)

    assert schedule["dataDate"] == "2026-10-27"
    assert schedule["bdlDataDate"] == "2026-10-28"


def test_data_date_check_is_skipped_after_season_end(data_root: Path) -> None:
    directory = _season_2026(data_root)
    _touch_csv(directory, date(2027, 5, 1))

    schedule = load_schedule(data_root, date(2027, 5, 2), 193)

    assert all(game["invalid"] is False for game in schedule["recent"])
