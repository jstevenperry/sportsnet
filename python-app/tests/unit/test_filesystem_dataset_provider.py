import csv
from concurrent.futures import ThreadPoolExecutor

import pytest

from sportsneurd.adapters.filesystem_resources import FilesystemDatasetProvider
from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.sports.mlb.module import MLB
from sportsneurd.sports.nba.module import NBA
from sportsneurd.sports.ncaabb.module import NCAABB
from sportsneurd.sports.nfl.module import NFL
from sportsneurd.sports.registry import SportRegistry


def _write(path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream).writerows(rows)


def test_training_years_require_every_season_file_and_participants(tmp_path) -> None:
    root = tmp_path / "NCAABB" / "data"
    directory = root / "2023"
    _write(
        directory / "tournament_participant_all.csv",
        [["team_name", "number_of_victories"], ["Alpha", "1"]],
    )
    provider = FilesystemDatasetProvider(
        tmp_path, SportRegistry((NCAABB, MLB)), require_ncaabb_alias_file=False
    )
    assert 2023 not in provider.available_training_years("NCAABB")


def test_nfl_training_years_come_from_data_folders_without_a_fixed_cap(
    tmp_path,
) -> None:
    root = tmp_path / "NFL" / "data"
    complete = ("Team-Offense.csv", "Team-Defense.csv", "tournament_result.csv")
    for year in (2009, 2024, 2030):
        for filename in complete:
            _write(root / str(year) / filename, [["header"], ["row"]])
    _write(root / "2031" / "Team-Offense.csv", [["header"], ["row"]])
    _write(root / "notes" / "Team-Offense.csv", [["header"], ["row"]])
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NFL,)))
    provider.build = lambda sport, years: None
    assert provider.available_training_years("NFL") == (2009, 2024, 2030)


def test_nba_training_years_come_from_data_folders_including_pre_2008(
    tmp_path,
) -> None:
    root = tmp_path / "NBA" / "data"
    complete = (
        "Team-Stats.csv",
        "Opponent-Stats.csv",
        "Advanced-Stats.csv",
        "Playoff-Participant-ALL.csv",
    )
    for year in (2000, 2008, 2025):
        for filename in complete:
            _write(root / str(year) / filename, [["header"], ["row"]])
    _write(root / "2026" / "Team-Stats.csv", [["header"], ["row"]])
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NBA,)))
    provider.build = lambda sport, years: None
    assert provider.available_training_years("NBA") == (2000, 2008, 2025)


def test_training_years_validate_layout_of_available_resources(tmp_path) -> None:
    root = tmp_path / "NCAABB" / "data"
    directory = root / "2023"
    _write(root / "SeasonData-Alias.csv", [["source", "canonical"]])
    _write(
        directory / "tournament_participant_all.csv",
        [["team_name", "number_of_victories"], ["Alpha", "1"]],
    )
    for filename, width in (
        ("BasicSeasonData.csv", 38),
        ("OpponentSeasonData.csv", 38),
        ("AdvancedSeasonData.csv", 34),
        ("AdvancedOpponentSeasonData.csv", 34),
    ):
        _write(directory / filename, [["invalid"] * width, ["header"] * width])
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NCAABB, MLB)))
    with pytest.raises(ValidationError, match="dataset has no participant examples"):
        provider.available_training_years("NCAABB")


def test_training_season_is_loaded_once_even_for_concurrent_requests(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def season(directory, year):
        calls.append(("season", year))
        return {"Alpha": SeasonData("mlb", year, "Alpha", (0.0,) * MLB.input_width)}

    def participants(path, year):
        calls.append(("participants", year))
        return (TournamentParticipant(year, "Alpha", MLB.output_classes[0]),)

    monkeypatch.setattr(
        "sportsneurd.adapters.filesystem_resources.load_mlb_season", season
    )
    monkeypatch.setattr(
        "sportsneurd.adapters.filesystem_resources.load_mlb_participants", participants
    )
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NCAABB, MLB)))
    year = MLB.training_years[0]
    with ThreadPoolExecutor(max_workers=4) as executor:
        datasets = list(
            executor.map(lambda _: provider.build("mlb", (year,)), range(8))
        )

    assert calls == [("season", year), ("participants", year)]
    assert all(dataset == datasets[0] for dataset in datasets)


def test_tournament_season_is_cached_and_reloaded_when_files_change(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []
    year = MLB.season_years[-1]
    directory = tmp_path / "MLB" / "data" / str(year)
    files = [
        directory / f"{year}-Team-{kind}.csv"
        for kind in ("Batting", "Pitching", "Fielding")
    ]
    for path in files:
        _write(path, [["a"]])

    def season(directory, year):
        calls.append(year)
        return {"Alpha": SeasonData("mlb", year, "Alpha", (0.0,) * MLB.input_width)}

    monkeypatch.setattr(
        "sportsneurd.adapters.filesystem_resources.load_mlb_season", season
    )
    provider = FilesystemDatasetProvider(tmp_path, SportRegistry((NCAABB, MLB)))
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(
            executor.map(
                lambda _: provider.load_tournament_season("mlb", year), range(8)
            )
        )
    assert calls == [year]
    assert all(result is results[0] for result in results)

    _write(files[0], [["a"], ["changed"]])
    assert provider.load_tournament_season("mlb", year) is not results[0]
    assert calls == [year, year]


def test_data_root_is_sport_data_directory_for_season_and_tournament_files(
    tmp_path,
) -> None:
    provider = FilesystemDatasetProvider(
        tmp_path, SportRegistry((MLB, NCAABB)), require_ncaabb_alias_file=False
    )

    assert provider.data_root("MLB") == str(tmp_path / "MLB" / "data")
    assert provider.data_root("NCAABB") == str(tmp_path / "NCAABB" / "data")


def test_season_directory_is_the_tournament_year_folder(tmp_path) -> None:
    provider = FilesystemDatasetProvider(
        tmp_path, SportRegistry((MLB, NCAABB)), require_ncaabb_alias_file=False
    )

    expected = tmp_path / "MLB" / "data" / "2024"
    assert provider.season_directory("MLB", 2024) == str(expected)
