"""Recent and upcoming games for the Predictions panel."""

import json
import os
from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta
from pathlib import Path

from sportsnet.domain.errors import ValidationError

FINAL_STATE = "final"
DEFAULT_LOOKBACK_DAYS = 7


def _identity(name: str) -> str:
    return name


def predictions_source(
    data_root: Callable[[str], str],
    canonical_team: Mapping[str, Callable[[str], str]],
    today: Callable[[], date] = date.today,
) -> Callable[[str, int], dict[str, object]]:
    """Return the per-sport schedule function used by the predictions route."""

    def schedule(sport: str, lookback_days: int) -> dict[str, object]:
        normalize = canonical_team.get(sport.upper(), _identity)
        return load_schedule(Path(data_root(sport)), today(), lookback_days, normalize)

    return schedule


def load_schedule(
    data_root: Path,
    today: date,
    lookback_days: int,
    canonical_team: Callable[[str], str] = _identity,
) -> dict[str, object]:
    """Return the active season's recent and upcoming games.

    The active season is the latest season whose earliest game is on or
    before ``today``. The lookback window may not reach before its start.
    """
    if lookback_days < 0:
        raise ValidationError("lookbackDays cannot be negative")
    year, games = _active_season(data_root, today)
    first_day = min(_day(game) for game in games)
    last_day = max(_day(game) for game in games)
    window_start = today - timedelta(days=lookback_days)
    if window_start < first_day:
        raise ValidationError(
            f"lookbackDays={lookback_days} reaches before the start of season "
            f"{year} ({first_day.isoformat()})"
        )
    season_ended = last_day < today
    data_date = _csv_data_date(data_root / str(year))
    bdl_date = _bdl_data_date(data_root / str(year))

    recent = []
    upcoming = []
    for game in sorted(games, key=lambda item: (_day(item), item["id"])):
        day = _day(game)
        if game.get("status_state") == FINAL_STATE:
            if window_start <= day <= today:
                recent.append(
                    _row(game, canonical_team)
                    | {"invalid": _is_invalid(data_date, day, season_ended)}
                )
        elif day >= today:
            upcoming.append(_row(game, canonical_team))

    return {
        "tournamentYear": year,
        "today": today.isoformat(),
        "lookbackDays": lookback_days,
        "windowStart": window_start.isoformat(),
        "dataDate": data_date.isoformat() if data_date else None,
        "bdlDataDate": bdl_date.isoformat() if bdl_date else None,
        "recent": recent,
        "upcoming": upcoming,
    }


def _active_season(data_root: Path, today: date) -> tuple[int, list[dict]]:
    seasons = data_root.iterdir() if data_root.is_dir() else ()
    years = sorted(
        (int(entry.name) for entry in seasons if _is_season_dir(entry)),
        reverse=True,
    )
    for year in years:
        games = _season_games(data_root / str(year))
        if games and min(_day(game) for game in games) <= today:
            return year, games
    raise ValidationError(f"no season has started by {today.isoformat()}")


def _is_season_dir(entry: Path) -> bool:
    return entry.is_dir() and entry.name.isdecimal()


def _season_games(directory: Path) -> list[dict]:
    games: dict[object, dict] = {}
    for path in sorted(directory.glob("games_*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            raise ValidationError(f"cannot read {path}: {error}") from error
        for game in payload.get("data", []):
            games.setdefault(game["id"], game)
    return list(games.values())


def _day(game: Mapping[str, object]) -> date:
    return date.fromisoformat(str(game["date"])[:10])


def _row(game: Mapping[str, object], canonical_team: Callable[[str], str]) -> dict:
    final = game.get("status_state") == FINAL_STATE
    return {
        "id": game["id"],
        "date": _day(game).isoformat(),
        "homeTeam": canonical_team(_team_name(game, "home_team")),
        "awayTeam": canonical_team(_team_name(game, "visitor_team")),
        "homeScore": game["home_team_score"] if final else None,
        "awayScore": game["visitor_team_score"] if final else None,
    }


def _team_name(game: Mapping[str, object], key: str) -> str:
    team = game.get(key)
    if not isinstance(team, Mapping) or not isinstance(team.get("full_name"), str):
        raise ValidationError(f"game is missing '{key}.full_name': {game!r}")
    return team["full_name"]


def _csv_data_date(directory: Path) -> date | None:
    return _latest_file_date(directory, "*.csv")


def _bdl_data_date(directory: Path) -> date | None:
    return _latest_file_date(directory, "games_*.json")


def _latest_file_date(directory: Path, pattern: str) -> date | None:
    stamps = [os.path.getmtime(path) for path in directory.glob(pattern)]
    return datetime.fromtimestamp(max(stamps)).date() if stamps else None


def _is_invalid(data_date: date | None, game_day: date, season_ended: bool) -> bool:
    return not season_ended and data_date is not None and data_date > game_day
