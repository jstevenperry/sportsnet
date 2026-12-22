from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from sportsneurd.domain.errors import ValidationError
from sportsneurd.sports.nba.csv_repository import (
    ADVANCED_STATS_FILE,
    OPPONENT_STATS_FILE,
    PARTICIPANT_FILE,
    TEAM_STATS_FILE,
    canonicalize_team,
    load_nba_participants,
    load_nba_season,
)
from sportsneurd.sports.nba.module import FEATURE_NAMES, NBA


def _write(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def _stats_row(team: str, base: int) -> list[str]:
    row = [str(base)] * 25
    row[0] = str(base)
    row[1] = team
    return row


def _advanced_row(team: str) -> list[str]:
    row = ["0"] * 31
    row[1] = team
    row[2] = "25"  # age
    row[3] = "50"  # wins
    row[4] = "32"  # losses
    row[5] = "48"  # pythagorean wins
    row[6] = "34"  # pythagorean losses
    row[7] = "1.5"  # margin of victory
    row[8] = "0.25"  # strength of schedule as percentage text
    row[9] = "2.0"  # simple rating system
    return row


OPPONENT = ("OPP", "Opponent")


def _game(
    home: tuple[str, str],
    visitor: tuple[str, str],
    home_score: int | None,
    visitor_score: int | None,
    status: str = "final",
) -> dict[str, object]:
    return {
        "status_state": status,
        "home_team": {"abbreviation": home[0], "full_name": home[1]},
        "visitor_team": {"abbreviation": visitor[0], "full_name": visitor[1]},
        "home_team_score": home_score,
        "visitor_team_score": visitor_score,
    }


def _write_games(directory: Path, name: str, games: list[dict[str, object]]) -> None:
    abbreviation = name[:3].upper()
    path = directory / f"games_{abbreviation}.json"
    path.write_text(json.dumps({"data": games}), encoding="utf-8")


def _write_season(directory: Path, teams: list[str]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    _write(
        directory / TEAM_STATS_FILE,
        [["h"] * 25, *[_stats_row(team, 2) for team in teams]],
    )
    _write(
        directory / OPPONENT_STATS_FILE,
        [["h"] * 25, *[_stats_row(team, 3) for team in teams]],
    )
    _write(
        directory / ADVANCED_STATS_FILE,
        [["g"] * 31, ["h"] * 31, *[_advanced_row(team) for team in teams]],
    )
    for team in teams:
        name = team.rstrip("*").strip()
        side = (name[:3].upper(), name)
        _write_games(
            directory,
            name,
            [
                _game(side, OPPONENT, 100, 90),
                _game(OPPONENT, side, 90, 80),
            ],
        )


def test_schema_has_51_features_and_six_classes() -> None:
    assert len(FEATURE_NAMES) == 51
    assert NBA.input_width == 51
    assert NBA.feature_schema_version == "nba-season-v2"
    assert NBA.output_classes == tuple(range(6))
    assert NBA.smoothing_multiplicities == (1, 2, 4, 8, 14, 14)


def test_team_name_canonicalization_strips_playoff_marker() -> None:
    assert canonicalize_team("Atlanta Hawks*") == "Atlanta Hawks"
    assert canonicalize_team("  Boston Celtics ") == "Boston Celtics"
    with pytest.raises(ValidationError):
        canonicalize_team("*")


@pytest.mark.parametrize(
    ("historical", "current"),
    [
        ("New Jersey Nets", "Brooklyn Nets"),
        ("New Orleans Hornets", "New Orleans Pelicans"),
        ("New Orleans/Oklahoma City Hornets", "New Orleans Pelicans"),
        ("Charlotte Bobcats", "Charlotte Hornets"),
        ("LA Clippers", "Los Angeles Clippers"),
    ],
)
def test_team_name_aliases_map_to_sportsreference_name(
    historical: str, current: str
) -> None:
    assert canonicalize_team(historical) == current
    assert canonicalize_team(f"{historical}*") == current
    assert canonicalize_team(current) == current


def test_season_loader_joins_files_and_derives_advanced_features(
    tmp_path: Path,
) -> None:
    _write_season(tmp_path, ["Alpha*", "Beta"])
    season = load_nba_season(tmp_path, 2020)
    assert set(season) == {"Alpha", "Beta"}
    features = dict(zip(FEATURE_NAMES, season["Alpha"].features, strict=True))
    assert features["nba_win_loss_percentage"] == pytest.approx(50 / 82)
    assert features["nba_simple_rating_system"] == pytest.approx(2.0)
    assert features["team_points"] == pytest.approx(2.0)
    assert features["opponent_points"] == pytest.approx(3.0)
    assert features["team_strength_of_schedule"] == pytest.approx(0.25)
    assert features["team_win_strength"] == pytest.approx(50 * 0.25)
    assert features["team_pythagorean_win_strength"] == pytest.approx(48 * 0.25)
    assert all(len(item.features) == 51 for item in season.values())


def test_season_loader_appends_home_and_away_win_loss_ratios(tmp_path: Path) -> None:
    _write_season(tmp_path, ["Alpha", "Beta"])
    alpha = ("ALP", "Alpha")
    _write_games(
        tmp_path,
        "Alpha",
        [
            _game(alpha, OPPONENT, 100, 90),
            _game(alpha, OPPONENT, 80, 90),
            _game(alpha, OPPONENT, 100, 90),
            _game(alpha, OPPONENT, None, None, status="scheduled"),
            _game(OPPONENT, alpha, 90, 95),
            _game(OPPONENT, alpha, 100, 80),
            _game(OPPONENT, alpha, 100, 90),
        ],
    )
    season = load_nba_season(tmp_path, 2020)
    features = dict(zip(FEATURE_NAMES, season["Alpha"].features, strict=True))
    assert features["team_home_win_loss_ratio"] == pytest.approx(2 / 3)
    assert features["team_away_win_loss_ratio"] == pytest.approx(1 / 3)


def test_ratios_exclude_equal_score_final_games_for_both_teams(
    tmp_path: Path,
) -> None:
    _write_season(tmp_path, ["Alpha", "Beta"])
    alpha = ("ALP", "Alpha")
    _write_games(
        tmp_path,
        "Alpha",
        [
            _game(alpha, OPPONENT, 100, 100),
            _game(alpha, OPPONENT, 100, 90),
            _game(OPPONENT, alpha, 90, 90),
            _game(OPPONENT, alpha, 90, 95),
        ],
    )
    season = load_nba_season(tmp_path, 2020)
    features = dict(zip(FEATURE_NAMES, season["Alpha"].features, strict=True))
    assert features["team_home_win_loss_ratio"] == pytest.approx(1.0)
    assert features["team_away_win_loss_ratio"] == pytest.approx(1.0)


def test_season_loader_rejects_team_without_games_file(tmp_path: Path) -> None:
    _write_season(tmp_path, ["Alpha", "Beta"])
    (tmp_path / "games_BET.json").unlink()
    with pytest.raises(ValidationError, match="missing games file"):
        load_nba_season(tmp_path, 2020)


def test_season_loader_rejects_team_mismatch_between_files(tmp_path: Path) -> None:
    _write_season(tmp_path, ["Alpha"])
    _write(
        tmp_path / OPPONENT_STATS_FILE,
        [["h"] * 25, _stats_row("Gamma", 3)],
    )
    with pytest.raises(ValidationError):
        load_nba_season(tmp_path, 2020)


def test_season_loader_rejects_wrong_stats_width(tmp_path: Path) -> None:
    _write_season(tmp_path, ["Alpha"])
    _write(
        tmp_path / TEAM_STATS_FILE,
        [["h"] * 25, ["1", "Alpha"]],
    )
    with pytest.raises(ValidationError, match="expected 25 fields"):
        load_nba_season(tmp_path, 2020)


def test_participant_loader_maps_victories_to_labels(tmp_path: Path) -> None:
    path = tmp_path / PARTICIPANT_FILE
    _write(
        path,
        [
            ["team_name", "number_of_victories"],
            ["Alpha*", "4"],
            ["Beta", "0"],
        ],
    )
    participants = load_nba_participants(path, 2025)
    assert [(item.team_name, item.victories) for item in participants] == [
        ("Alpha", 4),
        ("Beta", 0),
    ]


def test_participant_loader_rejects_out_of_range_victories(tmp_path: Path) -> None:
    path = tmp_path / PARTICIPANT_FILE
    _write(path, [["team_name", "number_of_victories"], ["Alpha", "6"]])
    with pytest.raises(ValidationError, match="outside 0 to 5"):
        load_nba_participants(path, 2025)


def test_participant_loader_rejects_bad_header(tmp_path: Path) -> None:
    path = tmp_path / PARTICIPANT_FILE
    _write(path, [["team", "wins"], ["Alpha", "1"]])
    with pytest.raises(ValidationError, match="expected header"):
        load_nba_participants(path, 2025)
