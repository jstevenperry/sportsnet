import csv
import io
from pathlib import Path

import pytest

from sportsnet.application.tournament import _nfl_playoff_comparison, _ranking_csv
from sportsnet.domain.errors import ValidationError
from sportsnet.sports.nfl.playoff_results import load_playoff_results

HEADER = ["Week", "Day", "Date", "Winner/tie", "", "Loser/tie", "Date", "PtsW", "PtsL"]
GAMES = [
    ("WildCard", "Team A", "Team B"),
    ("WildCard", "Team C", "Team D"),
    ("WildCard", "Team E", "Team F"),
    ("WildCard", "Team G", "Team H"),
    ("WildCard", "Team I", "Team J"),
    ("WildCard", "Team K", "Team L"),
    ("Division", "Team M", "Team A"),
    ("Division", "Team C", "Team E"),
    ("Division", "Team G", "Team N"),
    ("Division", "Team K", "Team I"),
    ("ConfChamp", "Team C", "Team M"),
    ("ConfChamp", "Team G", "Team K"),
    ("SuperBowl", "Team G", "Team C"),
]


def _write_results(path: Path, games=GAMES) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        for round_name, winner, loser in games:
            writer.writerow(
                [round_name, "Sun", "2000-01-01", winner, "", loser, "", 3, 1]
            )


def test_comparison_counts_actual_matchups_and_ranked_playoff_teams(
    tmp_path: Path,
) -> None:
    path = tmp_path / "playoff_results.csv"
    _write_results(path)
    games = load_playoff_results(path)
    assert games is not None
    names = [f"Team {letter}" for letter in "ABCXDEFGHIJKLMN"]
    scores = {team: float(len(names) - index) for index, team in enumerate(names)}
    comparison = _nfl_playoff_comparison(scores, games)
    assert "WildCard: 6/6 (100.0%)" in comparison
    assert "Division: 2/4 (50.0%)" in comparison
    assert "ConfChamp: 2/2 (100.0%)" in comparison
    assert "SuperBowl: 0/1 (0.0%)" in comparison
    assert "Overall: 10/13 (76.9%)" in comparison
    assert "Playoff teams in top 14: 13/14" in comparison
    assert "Champion: Team G (rank 8)" in comparison
    assert "Runner-up: Team C (rank 3)" in comparison


def test_bracket_advances_predictions_not_actual_winners(tmp_path: Path) -> None:
    path = tmp_path / "playoff_results.csv"
    _write_results(path, reversed(GAMES))
    games = load_playoff_results(path)
    assert games is not None
    names = [f"Team {letter}" for letter in "ABCDEFGHIJKLMN"]
    scores = {team: float(len(names) - index) for index, team in enumerate(names)}
    comparison = _nfl_playoff_comparison(scores, games)
    bracket = comparison.split("  Separate retrospective accuracy", 1)[0]
    assert (
        "Super Bowl: Team G (#7) vs Team A (#1) -> Team A [WRONG]"
        in bracket
    )
    assert (
        "Conference Championship: Team C (#3) vs Team A (#1) -> Team A [WRONG]"
    ) in bracket
    assert "Wild Card: Team G (#7) vs Team H (#8) -> Team G [CORRECT]" in bracket
    assert "Team N (#14): Wild Card bye" in bracket
    assert "Team M (#13): Wild Card bye" in bracket
    assert bracket.count(" -> ") == len(GAMES)
    assert bracket.count("Wild Card bye") == 2
    assert "Overall: 9/13" in bracket
    assert "Overall: 10/13" in comparison
    assert _nfl_playoff_comparison(scores, tuple(reversed(games))) == comparison


def test_missing_results_and_unknown_ranked_team(tmp_path: Path) -> None:
    path = tmp_path / "playoff_results.csv"
    assert load_playoff_results(path) is None
    _write_results(path)
    games = load_playoff_results(path)
    assert games is not None
    with pytest.raises(ValidationError, match="playoff teams missing from rankings"):
        _nfl_playoff_comparison({"Team A": 1.0}, games)


def test_team_aliases_and_ranking_ties_match_csv(tmp_path: Path) -> None:
    path = tmp_path / "playoff_results.csv"
    games = [
        (round_name, winner.replace("Team G", "Washington Redskins"), loser)
        for round_name, winner, loser in GAMES
    ]
    _write_results(path, games)
    results = load_playoff_results(path)
    assert results is not None
    names = {team for game in results for team in (game.winner, game.loser)}
    scores = dict.fromkeys(names, 1.0)
    rows = list(csv.reader(io.StringIO(_ranking_csv(scores, 1))))
    ranks = {row[1]: int(row[0]) for row in rows[1:]}
    comparison = _nfl_playoff_comparison(scores, results)
    expected = (
        f"Champion: Washington Commanders (rank {ranks['Washington Commanders']})"
    )
    assert expected in comparison


@pytest.mark.parametrize(
    "content, message",
    [
        ("bad,header\n", "invalid playoff results header"),
        (",".join(HEADER) + "\nWildCard,short\n", "expected 9 fields"),
        (",".join(HEADER) + '\n"unclosed\n', "cannot read playoff results"),
    ],
)
def test_invalid_csv_is_reported(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "playoff_results.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValidationError, match=message):
        load_playoff_results(path)


def test_incomplete_or_inconsistent_results_are_reported(tmp_path: Path) -> None:
    path = tmp_path / "playoff_results.csv"
    _write_results(path, GAMES[:-1])
    with pytest.raises(ValidationError, match="all four rounds"):
        load_playoff_results(path)
    _write_results(path, GAMES[:-1] + [("SuperBowl", "Team G", "Team M")])
    with pytest.raises(ValidationError, match="inconsistent playoff advancement"):
        load_playoff_results(path)


def test_unreadable_results_are_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "playoff_results.csv"

    def deny_open(*args: object, **kwargs: object) -> None:
        raise PermissionError("access denied")

    monkeypatch.setattr(Path, "open", deny_open)
    with pytest.raises(
        ValidationError, match="cannot read playoff results.*access denied"
    ):
        load_playoff_results(path)
