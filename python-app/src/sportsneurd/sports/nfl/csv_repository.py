"""CSV parser and deterministic merge for NFL season statistics."""

import csv
import math
import re
from collections.abc import Mapping
from pathlib import Path

from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.sports.games import read_team_games_ratios
from sportsneurd.sports.nfl.module import NFL

_OFFENSE_COLUMNS = (3, 4, 6, 5, *range(7, 28))
_DEFENSE_COLUMNS = (3, 4, 7, 6, 5, 9, 10, *range(12, 17), 18, 19, *range(21, 28))
_ALIASES = {
    "Oakland Raiders": "Las Vegas Raiders",
    "San Diego Chargers": "Los Angeles Chargers",
    "St Louis Rams": "Los Angeles Rams",
    "Washington Redskins": "Washington Commanders",
    "Washington Football Team": "Washington Commanders",
}
_AGGREGATE_NAMES = frozenset(
    {"League Average", "League Total", "League Totals", "Avg Team", "Avg Tm"}
)
_NUMBER = re.compile(
    r"[+-]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?|\.\d+)"
    r"(?:[eE][+-]?\d+)?\Z"
)


def _normalize_name(name: str) -> str:
    return name.strip().replace("*", "").replace(".", "").strip()


def canonicalize_team(name: str, aliases: Mapping[str, str] | None = None) -> str:
    normalized = _normalize_name(name)
    mapping = {
        _normalize_name(key): _normalize_name(value)
        for key, value in dict(aliases or {}).items()
    }
    mapping.update(_ALIASES)
    seen: set[str] = set()
    while normalized in mapping:
        if normalized in seen:
            raise ValidationError(f"cyclic NFL team alias: {normalized}")
        seen.add(normalized)
        normalized = mapping[normalized]
    if not normalized:
        raise ValidationError("team name cannot be empty")
    return normalized


def _read_rows(
    path: Path, year: int, width: int, header_count: int
) -> list[tuple[int, list[str]]]:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            try:
                rows = list(reader)
            except csv.Error as error:
                raise ValidationError(
                    f"{path} for year {year}: row {reader.line_num}: "
                    f"expected valid CSV, got {error}"
                ) from error
    except (OSError, UnicodeError) as error:
        raise ValidationError(f"cannot read {path} for year {year}: {error}") from error
    if len(rows) < header_count:
        raise ValidationError(
            f"{path} for year {year}: expected {header_count} header rows, "
            f"got {len(rows)}"
        )
    data = []
    for number, row in enumerate(rows[header_count:], start=header_count + 1):
        if not row or (len(row) == 1 and not row[0].strip()):
            continue
        if len(row) != width:
            raise ValidationError(
                f"{path} for year {year}: row {number}: expected {width} fields, "
                f"got {len(row)}"
            )
        data.append((number, row))
    return data


def _team(
    name: str,
    aliases: Mapping[str, str] | None,
    path: Path,
    year: int,
    row: int,
    column: int,
) -> str:
    try:
        return canonicalize_team(name, aliases)
    except ValidationError as error:
        raise ValidationError(
            f"{path} for year {year}: row {row}, column {column}: "
            f"expected valid team name, got {name!r}: {error}"
        ) from error


def _statistic(value: str, path: Path, year: int, row: int, index: int) -> float:
    raw = value.strip()
    if not raw:
        return 0.0
    if index in (25, 26) and raw.endswith("%"):
        raw = raw[:-1].strip()
    if not _NUMBER.fullmatch(raw):
        raise ValidationError(
            f"{path} for year {year}: row {row}, column {index + 1}: "
            f"expected finite numeric value, got {value!r}"
        )
    result = float(raw.replace(",", ""))
    if not math.isfinite(result):
        raise ValidationError(
            f"{path} for year {year}: row {row}, column {index + 1}: "
            f"expected finite numeric value, got {value!r}"
        )
    return result


def load_nfl_season(
    directory: Path,
    year: int,
    aliases: Mapping[str, str] | None = None,
    *,
    offense_file: str | None = None,
    defense_file: str | None = None,
) -> dict[str, SeasonData]:
    filenames = (
        offense_file or "Team-Offense.csv",
        defense_file or "Team-Defense.csv",
    )
    sources: list[dict[str, tuple[float, ...]]] = []
    for filename, columns in zip(
        filenames, (_OFFENSE_COLUMNS, _DEFENSE_COLUMNS), strict=True
    ):
        path = directory / filename
        parsed: dict[str, tuple[float, ...]] = {}
        for number, row in _read_rows(path, year, 28, 2):
            if _normalize_name(row[1]) in _AGGREGATE_NAMES:
                continue
            team = _team(row[1], aliases, path, year, number, 2)
            if team in parsed:
                raise ValidationError(
                    f"{path} for year {year}: row {number}, column 2: "
                    f"duplicate team {team!r}"
                )
            parsed[team] = tuple(
                _statistic(row[index], path, year, number, index) for index in columns
            )
        if not parsed:
            raise ValidationError(f"{path} for year {year}: no team rows")
        sources.append(parsed)
    offense, defense = sources
    if set(offense) != set(defense):
        raise ValidationError(
            f"{directory} for year {year}: incomplete NFL team join: "
            f"missing from {filenames[0]}: {sorted(set(defense) - set(offense))}; "
            f"missing from {filenames[1]}: {sorted(set(offense) - set(defense))}"
        )
    ratios = read_team_games_ratios(
        directory, lambda name: canonicalize_team(name, aliases)
    )
    missing_games = sorted(set(offense) - set(ratios))
    if missing_games:
        raise ValidationError(
            f"{directory} for year {year}: missing games file for teams: "
            f"{missing_games}"
        )
    return {
        team: SeasonData(
            "nfl", year, team, offense[team] + defense[team] + ratios[team]
        )
        for team in sorted(offense)
    }


def load_nfl_participants(
    path: Path,
    year: int,
    aliases: Mapping[str, str] | None = None,
) -> tuple[TournamentParticipant, ...]:
    participants: list[TournamentParticipant] = []
    seen: set[str] = set()
    for number, row in _read_rows(path, year, 2, 1):
        team = _team(row[0], aliases, path, year, number, 1)
        if team in seen:
            raise ValidationError(
                f"{path} for year {year}: row {number}, column 1: "
                f"duplicate participant {team!r}"
            )
        try:
            victories = int(row[1].strip())
        except ValueError as error:
            raise ValidationError(
                f"{path} for year {year}: row {number}, column 2: "
                f"expected integer label 0..5, got {row[1]!r}"
            ) from error
        if victories not in NFL.output_classes:
            raise ValidationError(
                f"{path} for year {year}: row {number}, column 2: "
                f"expected integer label 0..5, got {row[1]!r}"
            )
        seen.add(team)
        participants.append(TournamentParticipant(year, team, victories))
    if not participants:
        raise ValidationError(f"{path} for year {year}: no participant rows")
    return tuple(sorted(participants, key=lambda item: item.team_name))
