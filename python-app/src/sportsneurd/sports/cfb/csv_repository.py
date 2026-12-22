"""CSV parsers for college football season statistics and playoff labels."""

import csv
import math
import re
from pathlib import Path

from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.sports.cfb.module import (
    CFB,
    DEFENSE_FEATURE_NAMES,
    OFFENSE_FEATURE_NAMES,
    SPECIAL_TEAMS_FEATURE_NAMES,
)
from sportsneurd.sports.csv_values import parse_statistic

SEASON_FILES = (
    ("Offense.csv", 25, OFFENSE_FEATURE_NAMES),
    ("Defense.csv", 25, DEFENSE_FEATURE_NAMES),
    ("SpecialTeams.csv", 21, SPECIAL_TEAMS_FEATURE_NAMES),
)
# Columns 0-2 are rank, school, and games played. Columns 3+ are statistics.
_STATISTIC_START = 3
PLAYOFF_RANK_COUNT = 25
_ALIASES = {
    "Texas Christian": "TCU",
    "BYU": "Brigham Young",
    "Nevada-Las Vegas": "UNLV",
}
_RECORD_SUFFIX = re.compile(r"\s*\(\d+-\d+(?:-\d+)?\)\s*$")


def canonicalize_team(name: str) -> str:
    normalized = _RECORD_SUFFIX.sub("", name.strip()).strip()
    normalized = _ALIASES.get(normalized, normalized)
    if not normalized:
        raise ValidationError("team name cannot be empty")
    return normalized


def load_cfb_season(directory: Path, year: int) -> dict[str, SeasonData]:
    joined: dict[str, dict[str, float]] = {}
    for filename, width, names in SEASON_FILES:
        path = directory / filename
        parsed = _parse_season_file(path, width, names)
        if not joined:
            joined = parsed
            continue
        if set(parsed) != set(joined):
            raise ValidationError(f"{path}: incomplete CFB team join")
        for team, values in parsed.items():
            joined[team].update(values)
    result: dict[str, SeasonData] = {}
    for team, values in sorted(joined.items()):
        features = tuple(values[name] for name in CFB.feature_names)
        if len(features) != CFB.input_width or not all(map(math.isfinite, features)):
            raise ValidationError(f"{directory}: invalid CFB feature vector for {team}")
        result[team] = SeasonData("cfb", year, team, features)
    return result


def load_cfb_participants(
    path: Path,
    year: int,
) -> tuple[TournamentParticipant, ...]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
    except OSError as error:
        raise ValidationError(f"cannot read {path} for year {year}: {error}") from error
    if not rows:
        raise ValidationError(f"{path} for year {year}: missing header")
    participants: list[TournamentParticipant] = []
    seen: set[str] = set()
    for row_number, row in enumerate(rows[1:], start=2):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) < 4:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}: "
                "expected at least 4 fields, "
                f"got {len(row)}"
            )
        if row[1].strip() != "Final":
            continue
        try:
            rank = int(row[2].strip())
        except ValueError as error:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}, column 3: "
                f"expected integer rank, got {row[2]!r}"
            ) from error
        if not 1 <= rank <= PLAYOFF_RANK_COUNT:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}, column 3: "
                f"rank {rank} is outside 1 to {PLAYOFF_RANK_COUNT}"
            )
        team = canonicalize_team(row[3])
        if team in seen:
            raise ValidationError(
                f"{path} for year {year}: row {row_number}: "
                f"duplicate participant {team}"
            )
        seen.add(team)
        participants.append(TournamentParticipant(year, team, _playoff_label(rank)))
    if len(participants) != PLAYOFF_RANK_COUNT:
        raise ValidationError(
            f"{path} for year {year}: expected {PLAYOFF_RANK_COUNT} Final rows, "
            f"got {len(participants)}"
        )
    return tuple(sorted(participants, key=lambda item: item.team_name))


def _playoff_label(rank: int) -> int:
    if rank == 1:
        return 5
    if rank <= 3:
        return 6 - rank
    if rank <= 6:
        return 2
    if rank <= 12:
        return 1
    return 0


def _parse_season_file(
    path: Path,
    width: int,
    names: tuple[str, ...],
) -> dict[str, dict[str, float]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            rows = list(csv.reader(stream))
    except OSError as error:
        raise ValidationError(f"cannot read {path}: {error}") from error
    if len(rows) < 3:
        raise ValidationError(f"{path}: missing header")
    parsed: dict[str, dict[str, float]] = {}
    for row_number, row in enumerate(rows[2:], start=3):
        if not row or not any(field.strip() for field in row):
            continue
        if len(row) != width:
            raise ValidationError(
                f"{path}: row {row_number}: expected {width} fields, got {len(row)}"
            )
        team = canonicalize_team(row[1])
        if team in parsed:
            raise ValidationError(f"{path}: row {row_number}: duplicate team {team}")
        parsed[team] = _parse_fields(path, row_number, row, names)
    if not parsed:
        raise ValidationError(f"{path}: no team rows")
    return parsed


def _parse_fields(
    path: Path,
    row_number: int,
    row: list[str],
    names: tuple[str, ...],
) -> dict[str, float]:
    values: dict[str, float] = {}
    for offset, name in enumerate(names):
        index = _STATISTIC_START + offset
        values[name] = parse_statistic(row[index], path, row_number, index + 1)
    return values
