from __future__ import annotations

import csv
from pathlib import Path

import pytest

from sportsneurd.domain.errors import ValidationError
from sportsneurd.sports.cfb.csv_repository import (
    SEASON_FILES,
    _playoff_label,
    canonicalize_team,
    load_cfb_participants,
    load_cfb_season,
)
from sportsneurd.sports.cfb.module import CFB, FEATURE_NAMES


def _write(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def _write_season(directory: Path, schools: list[str]) -> None:
    for filename, width, _ in SEASON_FILES:
        rows: list[list[str]] = [[f"{filename} group"] * width, ["header"] * width]
        for school in schools:
            row = ["1"] * width
            row[1] = school
            rows.append(row)
        _write(directory / filename, rows)


def test_feature_count_matches_schema() -> None:
    assert len(FEATURE_NAMES) == 62
    assert CFB.output_classes == tuple(range(6))
    assert CFB.smoothing_multiplicities == (1, 1, 1, 2, 2, 2)


def test_season_loader_joins_files_and_maps_blank_to_zero(tmp_path: Path) -> None:
    schools = ["Alpha State", "Beta Tech"]
    _write_season(tmp_path, schools)
    season = load_cfb_season(tmp_path, 2020)
    assert set(season) == {"Alpha State", "Beta Tech"}
    assert len(season["Alpha State"].features) == 62


def test_season_loader_strips_record_and_applies_aliases(tmp_path: Path) -> None:
    assert canonicalize_team("Georgia (12-1)") == "Georgia"
    assert canonicalize_team("Texas Christian") == "TCU"
    assert canonicalize_team("BYU") == "Brigham Young"
    assert canonicalize_team("Nevada-Las Vegas") == "UNLV"
    assert canonicalize_team("Nevada") == "Nevada"


def test_season_loader_rejects_mismatched_teams(tmp_path: Path) -> None:
    _write_season(tmp_path, ["Alpha State"])
    rows = [["g"] * 25, ["h"] * 25, ["1"] * 25]
    rows[2][1] = "Gamma U"
    _write(tmp_path / SEASON_FILES[0][0], rows)
    with pytest.raises(ValidationError):
        load_cfb_season(tmp_path, 2020)


def _playoff_rows(extra: bool = False) -> list[list[str]]:
    rows = [["Index", "Date", "Rk", "Team", "Seed", "Note", "Conf", "Extra"]]
    for rank in range(1, 26):
        date = "Final" if rank <= 25 else "Semi"
        row = [str(rank), date, str(rank), f"School {rank} (10-2)", "", "", "X"]
        if extra:
            row.append("No game")
        rows.append(row)
    rows.append(["99", "Quarter", "3", "Ignored (9-3)", "", "", "X"])
    return rows


def _ranks(path: Path, year: int) -> dict[str, int]:
    return {
        item.team_name: item.victories for item in load_cfb_participants(path, year)
    }


def test_participants_keep_only_final_rows(tmp_path: Path) -> None:
    path = tmp_path / "playoff_results.csv"
    _write(path, _playoff_rows(extra=True))
    labels = _ranks(path, 2020)
    assert len(labels) == 25
    assert labels["School 1"] == 5
    assert "Ignored" not in labels


def test_playoff_rank_maps_to_label_bands(tmp_path: Path) -> None:
    labels = {rank: _playoff_label(rank) for rank in range(1, 26)}
    assert [labels[rank] for rank in (1, 2, 3)] == [5, 4, 3]
    assert {labels[rank] for rank in range(4, 7)} == {2}
    assert {labels[rank] for rank in range(7, 13)} == {1}
    assert {labels[rank] for rank in range(13, 26)} == {0}


def test_participants_allow_tie_rank_without_sixth(tmp_path: Path) -> None:
    rows = _playoff_rows()
    rows[6][2] = "5"
    rows[5][2] = "5"
    path = tmp_path / "playoff_results.csv"
    _write(path, rows)
    labels = _ranks(path, 2023)
    assert labels["School 5"] == 2
    assert labels["School 6"] == 2
    assert len(labels) == 25


def test_participants_reject_wrong_count(tmp_path: Path) -> None:
    rows = _playoff_rows()[:-2]
    path = tmp_path / "playoff_results.csv"
    _write(path, rows)
    with pytest.raises(ValidationError):
        load_cfb_participants(path, 2020)
