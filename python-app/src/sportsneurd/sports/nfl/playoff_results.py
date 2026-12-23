"""Read historical NFL playoff games for ranking comparisons."""

import csv
from dataclasses import dataclass
from pathlib import Path

from sportsneurd.domain.errors import ValidationError
from sportsneurd.sports.nfl.csv_repository import canonicalize_team

ROUNDS = ("WildCard", "Division", "ConfChamp", "SuperBowl")
_HEADER = (
    "Week",
    "Day",
    "Date",
    "Winner/tie",
    "",
    "Loser/tie",
    "Date",
    "PtsW",
    "PtsL",
)


@dataclass(frozen=True, slots=True)
class PlayoffGame:
    round: str
    winner: str
    loser: str
    winner_score: int
    loser_score: int


def load_playoff_results(path: Path) -> tuple[PlayoffGame, ...] | None:
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            header = next(reader, None)
            if header is None or tuple(field.strip() for field in header) != _HEADER:
                raise ValidationError(f"{path}: invalid playoff results header")
            games: list[PlayoffGame] = []
            seen: set[tuple[str, str]] = set()
            for row in reader:
                if not row or all(not field.strip() for field in row):
                    continue
                line = reader.line_num
                if len(row) != len(_HEADER):
                    raise ValidationError(
                        f"{path}: row {line}: expected {len(_HEADER)} fields, "
                        f"got {len(row)}"
                    )
                round_name = row[0].strip()
                if round_name not in ROUNDS:
                    raise ValidationError(
                        f"{path}: row {line}: unknown playoff round {round_name!r}"
                    )
                try:
                    winner = canonicalize_team(row[3])
                    loser = canonicalize_team(row[5])
                    winner_score = int(row[7])
                    loser_score = int(row[8])
                except (ValueError, ValidationError) as error:
                    raise ValidationError(
                        f"{path}: row {line}: invalid team or score: {error}"
                    ) from error
                if winner == loser or winner_score <= loser_score or loser_score < 0:
                    raise ValidationError(f"{path}: row {line}: invalid game result")
                if (round_name, winner) in seen or (round_name, loser) in seen:
                    raise ValidationError(
                        f"{path}: row {line}: team appears twice in {round_name}"
                    )
                seen.update(((round_name, winner), (round_name, loser)))
                games.append(
                    PlayoffGame(round_name, winner, loser, winner_score, loser_score)
                )
    except FileNotFoundError:
        return None
    except (OSError, UnicodeError, csv.Error) as error:
        raise ValidationError(f"cannot read playoff results {path}: {error}") from error

    if {game.round for game in games} != set(ROUNDS):
        raise ValidationError(f"{path}: playoff results must include all four rounds")
    if sum(game.round == "SuperBowl" for game in games) != 1:
        raise ValidationError(f"{path}: expected exactly one Super Bowl")
    by_round = {
        round_name: [game for game in games if game.round == round_name]
        for round_name in ROUNDS
    }
    for previous, following in zip(ROUNDS, ROUNDS[1:], strict=False):
        winners = {game.winner for game in by_round[previous]}
        entrants = {
            team for game in by_round[following] for team in (game.winner, game.loser)
        }
        if not winners.issubset(entrants) or (
            previous != "WildCard" and winners != entrants
        ):
            raise ValidationError(
                f"{path}: inconsistent playoff advancement from {previous} "
                f"to {following}"
            )
        if previous == "WildCard" and entrants.intersection(
            game.loser for game in by_round[previous]
        ):
            raise ValidationError(
                f"{path}: eliminated WildCard team appears in Division"
            )
    return tuple(games)
