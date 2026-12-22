"""CSV parsers for NBA season statistics and playoff victory labels."""

import csv
import math
from pathlib import Path

from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.sports.csv_values import parse_statistic
from sportsneurd.sports.games import read_team_games_ratios
from sportsneurd.sports.nba.module import (
    ADVANCED_FEATURE_NAMES,
    COMMON_FEATURE_NAMES,
    GAME_RATIO_FEATURE_NAMES,
    NBA,
    OPPONENT_FEATURE_NAMES,
    TEAM_FEATURE_NAMES,
)

TEAM_STATS_FILE = "Team-Stats.csv"
OPPONENT_STATS_FILE = "Opponent-Stats.csv"
ADVANCED_STATS_FILE = "Advanced-Stats.csv"
PARTICIPANT_FILE = "Playoff-Participant-ALL.csv"

# Column indexes in the Basketball Reference exports. Index 1 is the team name.
_TEAM_STAT_COLUMNS = (
    0,
    2,
    3,
    4,
    5,
    7,
    8,
    10,
    11,
    13,
    14,
    16,
    17,
    19,
    20,
    21,
    22,
    23,
    24,
)
_ADVANCED_STAT_COLUMNS = (2, 3, 4, 5, 6, 7, 8)
_ADVANCED_SRS_COLUMN = 9
_ADVANCED_WINS_COLUMN = 3
_ADVANCED_LOSSES_COLUMN = 4
_ADVANCED_PYTHAGOREAN_WINS_COLUMN = 5
_ADVANCED_SCHEDULE_COLUMN = 8
_ADVANCED_HEADER_ROWS = 2
_MAX_LABEL = 5
_ALIASES = {
    "New Jersey Nets": "Brooklyn Nets",
    "New Orleans Hornets": "New Orleans Pelicans",
    "New Orleans/Oklahoma City Hornets": "New Orleans Pelicans",
    "Charlotte Bobcats": "Charlotte Hornets",
    "LA Clippers": "Los Angeles Clippers",
    "Seattle SuperSonics": "Oklahoma City Thunder",
    "Vancouver Grizzlies": "Memphis Grizzlies",
}


def canonicalize_team(name: str) -> str:
    normalized = name.strip().rstrip("*").strip()
    if not normalized:
        raise ValidationError("team name cannot be empty")
    return _ALIASES.get(normalized, normalized)


def load_nba_season(directory: Path, year: int) -> dict[str, SeasonData]:
    team = _parse_stats_file(directory / TEAM_STATS_FILE, 1, TEAM_FEATURE_NAMES)
    opponent = _parse_stats_file(
        directory / OPPONENT_STATS_FILE, 1, OPPONENT_FEATURE_NAMES
    )
    advanced = _parse_advanced_file(directory / ADVANCED_STATS_FILE)
    if set(team) != set(opponent) or set(team) != set(advanced):
        raise ValidationError(f"{directory}: incomplete NBA team join for {year}")
    ratios = read_team_games_ratios(
        directory, canonicalize_team, exclude_equal_scores=True
    )
    missing_games = sorted(set(team) - set(ratios))
    if missing_games:
        raise ValidationError(
            f"{directory} for year {year}: missing games file for teams: "
            f"{missing_games}"
        )
    result: dict[str, SeasonData] = {}
    for name in sorted(team):
        values: dict[str, float] = {}
        values.update(advanced[name][0])
        values.update(team[name])
        values.update(opponent[name])
        values.update(advanced[name][1])
        values.update(zip(GAME_RATIO_FEATURE_NAMES, ratios[name], strict=True))
        features = tuple(values[feature] for feature in NBA.feature_names)
        if len(features) != NBA.input_width or not all(map(math.isfinite, features)):
            raise ValidationError(f"{directory}: invalid NBA feature vector for {name}")
        result[name] = SeasonData("nba", year, name, features)
    return result


def load_nba_participants(
    path: Path,
    year: int,
) -> tuple[TournamentParticipant, ...]:
    rows = _read_rows(path)
    if not rows:
        raise ValidationError(f"{path} for year {year}: missing header")
    header = [field.strip().casefold() for field in rows[0]]
    if header[:2] != ["team_name", "number_of_victories"]:
        raise ValidationError(
            f"{path} for year {year}: expected header team_name,number_of_victories"
        )
    participants: list[TournamentParticipant] = []
    seen: set[str] = set()
    for row_number, row in enumerate(rows[1:], start=2):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) < 2:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}: "
                f"expected 2 fields, got {len(row)}"
            )
        team = canonicalize_team(row[0])
        if team in seen:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}: "
                f"duplicate participant {team}"
            )
        seen.add(team)
        try:
            victories = int(row[1].strip())
        except ValueError as error:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}, column 2: "
                f"expected integer victories, got {row[1]!r}"
            ) from error
        if not 0 <= victories <= _MAX_LABEL:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}, column 2: "
                f"victories {victories} is outside 0 to {_MAX_LABEL}"
            )
        participants.append(TournamentParticipant(year, team, victories))
    if not participants:
        raise ValidationError(f"{path} for year {year}: no participant rows")
    return tuple(sorted(participants, key=lambda item: item.team_name))


def _read_rows(path: Path) -> list[list[str]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.reader(stream))
    except OSError as error:
        raise ValidationError(f"cannot read {path}: {error}") from error


def _parse_stats_file(
    path: Path,
    header_rows: int,
    names: tuple[str, ...],
) -> dict[str, dict[str, float]]:
    rows = _read_rows(path)
    if len(rows) <= header_rows:
        raise ValidationError(f"{path}: missing header")
    parsed: dict[str, dict[str, float]] = {}
    for row_number, row in enumerate(rows[header_rows:], start=header_rows + 1):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) != 25:
            raise ValidationError(
                f"{path}: row {row_number}: expected 25 fields, got {len(row)}"
            )
        team = canonicalize_team(row[1])
        if team in parsed:
            raise ValidationError(f"{path}: row {row_number}: duplicate team {team}")
        parsed[team] = {
            name: parse_statistic(row[index], path, row_number, index + 1)
            for name, index in zip(names, _TEAM_STAT_COLUMNS, strict=True)
        }
    if not parsed:
        raise ValidationError(f"{path}: no team rows")
    return parsed


def _parse_advanced_file(
    path: Path,
) -> dict[str, tuple[dict[str, float], dict[str, float]]]:
    rows = _read_rows(path)
    if len(rows) <= _ADVANCED_HEADER_ROWS:
        raise ValidationError(f"{path}: missing header")
    parsed: dict[str, tuple[dict[str, float], dict[str, float]]] = {}
    for row_number, row in enumerate(
        rows[_ADVANCED_HEADER_ROWS:], start=_ADVANCED_HEADER_ROWS + 1
    ):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) != 31:
            raise ValidationError(
                f"{path}: row {row_number}: expected 31 fields, got {len(row)}"
            )
        team = canonicalize_team(row[1])
        if team in parsed:
            raise ValidationError(f"{path}: row {row_number}: duplicate team {team}")
        values = {
            name: parse_statistic(row[index], path, row_number, index + 1)
            for name, index in zip(
                ADVANCED_FEATURE_NAMES[:7], _ADVANCED_STAT_COLUMNS, strict=True
            )
        }
        wins = parse_statistic(row[_ADVANCED_WINS_COLUMN], path, row_number, 4)
        losses = parse_statistic(row[_ADVANCED_LOSSES_COLUMN], path, row_number, 5)
        pythagorean_wins = parse_statistic(
            row[_ADVANCED_PYTHAGOREAN_WINS_COLUMN], path, row_number, 6
        )
        schedule = parse_statistic(row[_ADVANCED_SCHEDULE_COLUMN], path, row_number, 9)
        srs = parse_statistic(row[_ADVANCED_SRS_COLUMN], path, row_number, 10)
        common = {
            COMMON_FEATURE_NAMES[0]: _win_loss_percentage(wins, losses),
            COMMON_FEATURE_NAMES[1]: srs,
        }
        values["team_win_strength"] = wins * schedule if wins > 0 else 0.0
        values["team_pythagorean_win_strength"] = (
            pythagorean_wins * schedule if wins > 0 else 0.0
        )
        parsed[team] = (common, values)
    if not parsed:
        raise ValidationError(f"{path}: no team rows")
    return parsed


def _win_loss_percentage(wins: float, losses: float) -> float:
    total = wins + losses
    return wins / total if total > 0 else 0.0
