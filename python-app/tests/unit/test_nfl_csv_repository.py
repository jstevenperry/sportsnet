import csv
from pathlib import Path

import pytest

from sportsnet.domain.datasets import assemble_dataset
from sportsnet.domain.errors import ValidationError
from sportsnet.sports.nfl.csv_repository import (
    canonicalize_team,
    load_nfl_participants,
    load_nfl_season,
)
from sportsnet.sports.nfl.module import NFL


def write(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def row(team: str, offset: int = 0) -> list[str]:
    values = [str(offset + i) for i in range(28)]
    values[1] = team
    return values


def season_file(directory: Path, kind: str, rows: list[list[str]]) -> Path:
    path = directory / f"2022-Team-{kind}.csv"
    write(path, [["any header"], ["another", "header"]] + rows)
    return path


def test_exact_mapping_aliases_headers_and_aggregate_exclusion(tmp_path: Path) -> None:
    offense = row(" Washington Redskins*. ")
    defense = row("Washington Football Team", 100)
    defense[17] = defense[20] = "ignored"
    for kind, values in (("Offense", offense), ("Defense", defense)):
        aggregate = row("League Average")
        aggregate[3] = "not numeric"
        season_file(tmp_path, kind, [aggregate, values])
    path = tmp_path / "2022-2023-tournament_result.csv"
    write(path, [["any"], [" Washington Commanders* ", "5"]])
    records = load_nfl_season(tmp_path, 2022)
    participants = load_nfl_participants(path, 2022)
    assert list(records) == ["Washington Commanders"]
    record = records["Washington Commanders"]
    assert (record.sport, record.year, record.team_name) == (
        "nfl",
        2022,
        "Washington Commanders",
    )
    offense_columns = (3, 4, 6, 5, *range(7, 28))
    defense_columns = (3, 4, 7, 6, 5, 9, 10, *range(12, 17), 18, 19, *range(21, 28))
    assert record.features == tuple(float(i) for i in offense_columns) + tuple(
        float(100 + i) for i in defense_columns
    )
    assert assemble_dataset(NFL, {2022: records}, participants, (2022,)).labels == (5,)


def test_blank_percent_and_ordered_team_results(tmp_path: Path) -> None:
    for kind in ("Offense", "Defense"):
        first = row("Zeta")
        second = row("Alpha")
        first[3] = " "
        first[25] = " 34.5% "
        first[26] = "1.25%"
        season_file(tmp_path, kind, [first, second])
    records = load_nfl_season(tmp_path, 2022)
    assert list(records) == ["Alpha", "Zeta"]
    values = records["Zeta"].features
    assert (values[0], values[22], values[23], values[25], values[43], values[44]) == (
        0.0,
        34.5,
        1.25,
        0.0,
        34.5,
        1.25,
    )


@pytest.mark.parametrize("value", ["oops", "NaN", "inf", "%", "1%2", "1%"])
def test_invalid_statistics_are_contextual(tmp_path: Path, value: str) -> None:
    offense = row("Alpha")
    offense[3] = value
    season_file(tmp_path, "Offense", [offense])
    with pytest.raises(
        ValidationError, match=r"2022-Team-Offense.csv.*2022.*row 3.*column 4"
    ):
        load_nfl_season(tmp_path, 2022)


@pytest.mark.parametrize("kind", ["Offense", "Defense"])
def test_rejects_duplicate_canonical_team(tmp_path: Path, kind: str) -> None:
    season_file(
        tmp_path,
        "Offense",
        [
            row("Washington Redskins"),
            *([row("Washington Commanders")] if kind == "Offense" else []),
        ],
    )
    season_file(
        tmp_path,
        "Defense",
        [
            row("Washington Football Team"),
            *([row("Washington Commanders")] if kind == "Defense" else []),
        ],
    )
    with pytest.raises(ValidationError, match="duplicate.*Washington Commanders"):
        load_nfl_season(tmp_path, 2022)


def test_incomplete_joins_and_missing_participant_team(tmp_path: Path) -> None:
    season_file(tmp_path, "Offense", [row("Alpha")])
    season_file(tmp_path, "Defense", [row("Beta")])
    with pytest.raises(ValidationError, match="incomplete.*join"):
        load_nfl_season(tmp_path, 2022)
    season_file(tmp_path, "Defense", [row("Alpha")])
    path = tmp_path / "participants.csv"
    write(path, [["header"], ["Beta", "1"]])
    with pytest.raises(ValidationError, match="missing season data.*Beta"):
        assemble_dataset(
            NFL,
            {2022: load_nfl_season(tmp_path, 2022)},
            load_nfl_participants(path, 2022),
            (2022,),
        )


@pytest.mark.parametrize("value", ["", " ", "6", "-1", "1.0", "NaN"])
def test_invalid_labels(tmp_path: Path, value: str) -> None:
    path = tmp_path / "participants.csv"
    write(path, [["header"], ["Alpha", value]])
    with pytest.raises(
        ValidationError, match=r"participants.csv.*2022.*row 2.*column 2"
    ):
        load_nfl_participants(path, 2022)


def test_participant_duplicates_aliases_and_all_classes(tmp_path: Path) -> None:
    path = tmp_path / "participants.csv"
    write(path, [["header"]] + [[f"Team {i}", str(i)] for i in range(6)])
    assert tuple(p.victories for p in load_nfl_participants(path, 2022)) == tuple(
        range(6)
    )
    write(
        path,
        [["header"], ["Washington Redskins", "1"], ["Washington Football Team", "2"]],
    )
    with pytest.raises(ValidationError, match="duplicate participant"):
        load_nfl_participants(path, 2022)
    assert (
        canonicalize_team(" Alias*. ", {"Alias": "Washington Redskins"})
        == "Washington Commanders"
    )
    with pytest.raises(ValidationError, match="cyclic"):
        canonicalize_team("A", {"A": "B", "B": "A"})


@pytest.mark.parametrize("target", ["season", "participant"])
def test_width_empty_team_missing_headers_and_missing_file(
    tmp_path: Path, target: str
) -> None:
    path = tmp_path / (
        "2022-Team-Offense.csv" if target == "season" else "participants.csv"
    )
    load = (
        (lambda: load_nfl_season(tmp_path, 2022))
        if target == "season"
        else (lambda: load_nfl_participants(path, 2022))
    )
    with pytest.raises(ValidationError, match="2022"):
        load()
    write(path, [])
    with pytest.raises(ValidationError, match="header"):
        load()
    headers = [["header"], ["header"]] if target == "season" else [["header"]]
    write(path, headers + [["wrong"]])
    with pytest.raises(ValidationError, match="expected.*fields"):
        load()
    bad = row(" ") if target == "season" else [" ", "1"]
    write(path, headers + [bad])
    with pytest.raises(ValidationError, match=r"row [23].*column [12]"):
        load()


def test_year_manifests_and_missing_team_rows(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="year"):
        load_nfl_season(tmp_path, 2008)
    with pytest.raises(ValidationError, match="year"):
        load_nfl_participants(tmp_path / "x", 2023)
    season_file(tmp_path, "Offense", [row("League Average")])
    with pytest.raises(ValidationError, match="no team rows"):
        load_nfl_season(tmp_path, 2022)


@pytest.mark.parametrize("target", ["season", "participant"])
def test_blank_fields_are_not_a_blank_line(tmp_path: Path, target: str) -> None:
    if target == "season":
        path = season_file(tmp_path, "Offense", [[""] * 28])
        load = lambda: load_nfl_season(tmp_path, 2022)  # noqa: E731
    else:
        path = tmp_path / "participants.csv"
        write(path, [["header"], ["", ""]])
        load = lambda: load_nfl_participants(path, 2022)  # noqa: E731
    with pytest.raises(ValidationError, match=r"row [23].*column [12]"):
        load()


def test_2023_season_and_missing_defense_file(tmp_path: Path) -> None:
    path = tmp_path / "2023-Team-Offense.csv"
    write(path, [["a"], ["b"], row("Alpha")])
    with pytest.raises(ValidationError, match=r"2023-Team-Defense.csv.*2023"):
        load_nfl_season(tmp_path, 2023)
    write(tmp_path / "2023-Team-Defense.csv", [["a"], ["b"], row("Alpha")])
    assert load_nfl_season(tmp_path, 2023)["Alpha"].year == 2023


def test_error_row_number_after_blank_line_and_overflow(tmp_path: Path) -> None:
    bad = row("Alpha")
    bad[3] = "1e999"
    season_file(tmp_path, "Offense", [[], bad])
    with pytest.raises(ValidationError, match=r"row 4.*column 4.*1e999"):
        load_nfl_season(tmp_path, 2022)


def test_invalid_csv_reports_source_year_and_row(tmp_path: Path) -> None:
    path = tmp_path / "2022-Team-Offense.csv"
    path.write_text('header\nheader\n"unterminated', encoding="utf-8")
    with pytest.raises(ValidationError, match=r"Offense.csv.*2022.*row 3.*CSV"):
        load_nfl_season(tmp_path, 2022)
