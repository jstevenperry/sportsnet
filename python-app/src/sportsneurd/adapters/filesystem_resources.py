"""Path-safe production CSV dataset provider."""

from collections.abc import Mapping
from pathlib import Path
from threading import Lock

from sportsneurd.domain.datasets import TrainingDataset, assemble_dataset
from sportsneurd.domain.errors import ValidationError
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.domain.schemas import SportSchema
from sportsneurd.sports.cfb.csv_repository import (
    load_cfb_participants,
    load_cfb_season,
)
from sportsneurd.sports.mlb.csv_repository import (
    load_mlb_participants,
    load_mlb_season,
)
from sportsneurd.sports.nba.csv_repository import (
    ADVANCED_STATS_FILE,
    OPPONENT_STATS_FILE,
    PARTICIPANT_FILE,
    TEAM_STATS_FILE,
    load_nba_participants,
    load_nba_season,
)
from sportsneurd.sports.ncaabb.csv_repository import (
    load_aliases,
    load_ncaabb_participants,
    load_ncaabb_season,
)
from sportsneurd.sports.nfl.csv_repository import (
    load_nfl_participants,
    load_nfl_season,
)
from sportsneurd.sports.nfl.playoff_results import PlayoffGame, load_playoff_results
from sportsneurd.sports.registry import SportRegistry

_CFB_SEASON_FILES = ("Offense.csv", "Defense.csv", "SpecialTeams.csv")
_CFB_PLAYOFF_FILE = "playoff_results.csv"
_NBA_SEASON_FILES = (TEAM_STATS_FILE, OPPONENT_STATS_FILE, ADVANCED_STATS_FILE)


class FilesystemDatasetProvider:
    def __init__(
        self,
        resource_root: Path,
        registry: SportRegistry,
        *,
        require_ncaabb_alias_file: bool = True,
    ) -> None:
        self.resource_root = resource_root.resolve()
        self.registry = registry
        self.require_ncaabb_alias_file = require_ncaabb_alias_file
        self._training_seasons: dict[
            tuple[str, int],
            tuple[
                tuple[tuple[int, int, int] | None, ...],
                Mapping[str, SeasonData],
                tuple[TournamentParticipant, ...],
            ],
        ] = {}
        self._training_seasons_lock = Lock()
        self._tournament_seasons: dict[
            tuple[str, int],
            tuple[tuple[tuple[int, int, int] | None, ...], Mapping[str, SeasonData]],
        ] = {}
        self._tournament_seasons_lock = Lock()

    def build(self, sport: str, years: tuple[int, ...]) -> TrainingDataset:
        schema = self.registry.get(sport)
        if not years or len(set(years)) != len(years):
            raise ValidationError("dataset years must be non-empty and unique")
        seasons: dict[int, Mapping[str, SeasonData]] = {}
        participants: list[TournamentParticipant] = []
        for year in years:
            season, year_participants = self._training_season(schema, year)
            seasons[year] = season
            participants.extend(year_participants)
        return assemble_dataset(schema, seasons, participants, years)

    def _training_season(
        self, schema: SportSchema, year: int
    ) -> tuple[Mapping[str, SeasonData], tuple[TournamentParticipant, ...]]:
        key = (schema.sport_id.casefold(), year)
        with self._training_seasons_lock:
            sport_root = self._sport_root(schema)
            directory = sport_root / "data" / str(year)
            self._assert_beneath_root(directory)
            if key[0] == "ncaabb":
                paths = (
                    sport_root / "data" / "SeasonData-Alias.csv",
                    directory / "tournament_participant_all.csv",
                    *(
                        directory / name
                        for name in (
                            "BasicSeasonData.csv",
                            "OpponentSeasonData.csv",
                            "AdvancedSeasonData.csv",
                            "AdvancedOpponentSeasonData.csv",
                        )
                    ),
                )
            elif key[0] == "mlb":
                paths = (
                    directory / "playoff-results.csv",
                    *(
                        directory / f"{year}-Team-{kind}.csv"
                        for kind in ("Batting", "Pitching", "Fielding")
                    ),
                )
            elif key[0] == "cfb":
                paths = (
                    *(directory / name for name in _CFB_SEASON_FILES),
                    directory / _CFB_PLAYOFF_FILE,
                )
            elif key[0] == "nba":
                paths = (
                    *(directory / name for name in _NBA_SEASON_FILES),
                    directory / PARTICIPANT_FILE,
                    *sorted(directory.glob("games_*.json")),
                )
            elif key[0] == "nfl":
                paths = (
                    directory / "tournament_result.csv",
                    directory / "Team-Offense.csv",
                    directory / "Team-Defense.csv",
                    *sorted(directory.glob("games_*.json")),
                )
            else:
                raise ValidationError(
                    f"no filesystem CSV adapter is configured for {schema.sport_id}"
                )
            signature = _file_signature(paths)
            cached = self._training_seasons.get(key)
            if cached is not None and cached[0] == signature:
                return cached[1], cached[2]
            if key[0] == "ncaabb":
                alias_path = sport_root / "data" / "SeasonData-Alias.csv"
                if alias_path.exists():
                    aliases = load_aliases(alias_path)
                elif self.require_ncaabb_alias_file:
                    raise ValidationError(
                        f"required alias file is missing: {alias_path.name}"
                    )
                else:
                    aliases = None
                participants = load_ncaabb_participants(
                    directory / "tournament_participant_all.csv", year, aliases
                )
                season = load_ncaabb_season(
                    directory,
                    year,
                    aliases,
                    participant_names={item.team_name for item in participants},
                )
                participants = tuple(
                    item for item in participants if item.team_name in season
                )
            elif key[0] == "mlb":
                season = load_mlb_season(directory, year)
                participants = load_mlb_participants(
                    directory / "playoff-results.csv", year
                )
            elif key[0] == "cfb":
                season = load_cfb_season(directory, year)
                participants = load_cfb_participants(
                    directory / _CFB_PLAYOFF_FILE, year
                )
            elif key[0] == "nba":
                season = load_nba_season(directory, year)
                participants = load_nba_participants(directory / PARTICIPANT_FILE, year)
            else:
                season = load_nfl_season(directory, year)
                participants = load_nfl_participants(
                    directory / "tournament_result.csv", year
                )
            if signature == _file_signature(paths):
                self._training_seasons[key] = (signature, season, participants)
            else:
                self._training_seasons.pop(key, None)
            return season, participants

    def _data_folder_years(self, sport_root: Path) -> tuple[int, ...]:
        data_root = sport_root / "data"
        self._assert_beneath_root(data_root)
        if not data_root.is_dir():
            return ()
        return tuple(
            sorted(
                int(entry.name)
                for entry in data_root.iterdir()
                if entry.is_dir() and entry.name.isdecimal()
            )
        )

    def available_training_years(self, sport: str) -> tuple[int, ...]:
        schema = self.registry.get(sport)
        root = self._sport_root(schema)
        sport_name = schema.sport_id.casefold()
        available: list[int] = []
        candidates = (
            self._data_folder_years(root)
            if sport_name in ("nba", "nfl")
            else schema.training_years
        )
        for year in candidates:
            directory = root / "data" / str(year)
            required: tuple[str, ...]
            if sport_name == "ncaabb":
                required = (
                    "BasicSeasonData.csv",
                    "OpponentSeasonData.csv",
                    "AdvancedSeasonData.csv",
                    "AdvancedOpponentSeasonData.csv",
                    "tournament_participant_all.csv",
                )
            elif sport_name == "mlb":
                required = (
                    f"{year}-Team-Batting.csv",
                    f"{year}-Team-Pitching.csv",
                    f"{year}-Team-Fielding.csv",
                    "playoff-results.csv",
                )
            elif sport_name == "cfb":
                required = (*_CFB_SEASON_FILES, _CFB_PLAYOFF_FILE)
            elif sport_name == "nba":
                required = (*_NBA_SEASON_FILES, PARTICIPANT_FILE)
            elif sport_name == "nfl":
                required = (
                    "Team-Offense.csv",
                    "Team-Defense.csv",
                    "tournament_result.csv",
                )
            else:
                raise ValidationError(
                    f"no filesystem CSV adapter is configured for {schema.sport_id}"
                )
            if not directory.is_dir() or any(
                not (directory / filename).is_file() for filename in required
            ):
                continue
            self.build(schema.sport_id, (year,))
            available.append(year)
        return tuple(available)

    def data_root(self, sport: str) -> str:
        """Return the root directory holding the sport's season and tournament data."""
        schema = self.registry.get(sport)
        return str(self._sport_root(schema) / "data")

    def season_directory(self, sport: str, year: int) -> str:
        """Return the directory holding one tournament year's season data."""
        schema = self.registry.get(sport)
        return str(self._sport_root(schema) / "data" / str(year))

    def load_tournament_season(self, sport: str, year: int) -> Mapping[str, SeasonData]:
        schema = self.registry.get(sport)
        sport_root = self._sport_root(schema)
        directory = sport_root / "data" / str(year)
        self._assert_beneath_root(directory)
        key = (schema.sport_id.casefold(), year)
        alias_path = sport_root / "data" / "SeasonData-Alias.csv"
        if key[0] == "ncaabb":
            if not alias_path.is_file() and self.require_ncaabb_alias_file:
                raise ValidationError(
                    f"required alias file is missing: {alias_path.name}"
                )
            paths = (
                alias_path,
                *(
                    directory / name
                    for name in (
                        "BasicSeasonData.csv",
                        "OpponentSeasonData.csv",
                        "AdvancedSeasonData.csv",
                        "AdvancedOpponentSeasonData.csv",
                    )
                ),
            )
        elif key[0] == "mlb":
            paths = tuple(
                directory / f"{year}-Team-{kind}.csv"
                for kind in ("Batting", "Pitching", "Fielding")
            )
        elif key[0] == "cfb":
            paths = tuple(directory / name for name in _CFB_SEASON_FILES)
        elif key[0] == "nba":
            paths = (
                *(directory / name for name in _NBA_SEASON_FILES),
                *sorted(directory.glob("games_*.json")),
            )
        elif key[0] == "nfl":
            paths = (
                *(directory / f"Team-{kind}.csv" for kind in ("Offense", "Defense")),
                *sorted(directory.glob("games_*.json")),
            )
        else:
            raise ValidationError(f"no tournament CSV adapter for {schema.sport_id}")
        with self._tournament_seasons_lock:
            signature = _file_signature(paths)
            cached = self._tournament_seasons.get(key)
            if cached is not None and cached[0] == signature:
                return cached[1]
            if key[0] == "ncaabb":
                aliases = load_aliases(alias_path) if alias_path.is_file() else None
                season = load_ncaabb_season(directory, year, aliases)
            elif key[0] == "mlb":
                season = load_mlb_season(directory, year)
            elif key[0] == "cfb":
                season = load_cfb_season(directory, year)
            elif key[0] == "nba":
                season = load_nba_season(directory, year)
            else:
                season = load_nfl_season(directory, year)
            if signature == _file_signature(paths):
                self._tournament_seasons[key] = (signature, season)
            else:
                self._tournament_seasons.pop(key, None)
            return season

    def available_tournament_years(self, sport: str) -> tuple[int, ...]:
        schema = self.registry.get(sport)
        data_root = self._sport_root(schema) / "data"
        self._assert_beneath_root(data_root)
        if not data_root.is_dir():
            return ()
        years: list[int] = []
        for entry in data_root.iterdir():
            if not entry.is_dir() or not entry.name.isdecimal():
                continue
            year = int(entry.name)
            paths = self._tournament_input_paths(schema, year)
            if all(path.is_file() for path in paths):
                years.append(year)
        return tuple(sorted(years))

    def _tournament_input_paths(
        self, schema: SportSchema, year: int
    ) -> tuple[Path, ...]:
        sport_root = self._sport_root(schema)
        directory = sport_root / "data" / str(year)
        sport_name = schema.sport_id.casefold()
        if sport_name == "ncaabb":
            required: list[Path] = [
                directory / name
                for name in (
                    "BasicSeasonData.csv",
                    "OpponentSeasonData.csv",
                    "AdvancedSeasonData.csv",
                    "AdvancedOpponentSeasonData.csv",
                )
            ]
            if self.require_ncaabb_alias_file:
                required.append(sport_root / "data" / "SeasonData-Alias.csv")
            return tuple(required)
        if sport_name == "mlb":
            return tuple(
                directory / f"{year}-Team-{kind}.csv"
                for kind in ("Batting", "Pitching", "Fielding")
            )
        if sport_name == "cfb":
            return tuple(directory / name for name in _CFB_SEASON_FILES)
        if sport_name == "nba":
            return tuple(directory / name for name in _NBA_SEASON_FILES)
        if sport_name == "nfl":
            return tuple(
                directory / f"Team-{kind}.csv" for kind in ("Offense", "Defense")
            )
        raise ValidationError(f"no tournament CSV adapter for {schema.sport_id}")

    def load_nfl_playoff_results(self, year: int) -> tuple[PlayoffGame, ...] | None:
        try:
            path = (
                self._sport_root(self.registry.get("nfl"))
                / "data"
                / str(year)
                / "playoff_results.csv"
            )
            self._assert_beneath_root(path)
            return load_playoff_results(path)
        except OSError as error:
            raise ValidationError(
                f"cannot resolve NFL playoff results for {year}: {error}"
            ) from error

    def _sport_root(self, schema: SportSchema) -> Path:
        root = self.resource_root / schema.sport_id.upper()
        self._assert_beneath_root(root)
        return root

    def _assert_beneath_root(self, path: Path) -> None:
        resolved = path.resolve()
        if (
            resolved != self.resource_root
            and self.resource_root not in resolved.parents
        ):
            raise ValidationError("resource path escapes configured read root")


def _file_signature(paths: tuple[Path, ...]) -> tuple[tuple[int, int, int] | None, ...]:
    signature: list[tuple[int, int, int] | None] = []
    for path in paths:
        try:
            stat = path.stat()
        except FileNotFoundError:
            signature.append(None)
        else:
            signature.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
    return tuple(signature)
