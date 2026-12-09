"""Persisted-model tournament inference with plugin-owned scoring parameters."""

import csv
import gc
import io
import logging
import time
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray

from sportsnet.application.management import ManagementService
from sportsnet.domain.errors import NotFoundError, RepositoryError, ValidationError
from sportsnet.domain.events import ManagementEventType
from sportsnet.domain.models import ModelHandle, SeasonData
from sportsnet.domain.schemas import SportSchema
from sportsnet.sports.nfl.playoff_results import ROUNDS, PlayoffGame
from sportsnet.sports.registry import SportRegistry
from sportsnet.status import Outcome, Progress, RunType, StatusService

logger = logging.getLogger(__name__)


class TournamentData(Protocol):
    def load_tournament_season(
        self, sport: str, year: int
    ) -> Mapping[str, SeasonData]: ...


class TournamentModels(Protocol):
    def read_manifest(self, model_id: str, sport: str) -> Mapping[str, object]: ...

    def load(self, model_id: str, sport: str, schema: SportSchema) -> ModelHandle: ...


class TournamentBackend(Protocol):
    def predict_scores(self, model: object, features: NDArray[Any]) -> NDArray[Any]: ...


@dataclass(frozen=True, slots=True)
class TournamentPlugin:
    sport_id: str
    tournament_year: int
    description: str
    output_type: str


class TournamentService:
    def __init__(
        self,
        *,
        registry: SportRegistry,
        data: TournamentData,
        models: TournamentModels,
        backend: TournamentBackend,
        management: ManagementService,
        plugins: Sequence[TournamentPlugin],
        distance_factor: float = 0.0,
        allow_evaluation_years_for_prediction: bool = False,
        plugin_available: Callable[[TournamentPlugin], bool] | None = None,
        nfl_playoff_results: Callable[[int], tuple[PlayoffGame, ...] | None]
        | None = None,
        status: StatusService | None = None,
    ) -> None:
        if not np.isfinite(distance_factor):
            raise ValidationError("tournament distance factor must be finite")
        self.registry = registry
        self.status = status or StatusService()
        self.data = data
        self.models = models
        self.backend = backend
        self.management = management
        self.plugins = tuple(plugins)
        self.plugin_available = plugin_available
        self.nfl_playoff_results = nfl_playoff_results
        self.distance_factor = distance_factor
        self.allow_evaluation_years_for_prediction = (
            allow_evaluation_years_for_prediction
        )
        if any(
            plugin.output_type not in {"BRACKET", "TEAM_RANKING"} for plugin in plugins
        ):
            raise ValidationError("unsupported tournament plugin output type")
        keys = [
            (plugin.sport_id.casefold(), plugin.tournament_year) for plugin in plugins
        ]
        if len(set(keys)) != len(keys):
            raise ValidationError("duplicate tournament plugin")

    def years(self, sport: str) -> tuple[Mapping[str, object], ...]:
        return tuple(
            {
                "tournamentYear": plugin.tournament_year,
                "pluginDescription": plugin.description,
                "outputType": plugin.output_type,
            }
            for plugin in sorted(
                self.plugins,
                key=lambda item: (item.tournament_year, item.description),
            )
            if plugin.sport_id.casefold() == sport.casefold()
            and (self.plugin_available is None or self.plugin_available(plugin))
        )

    def run(self, sport: str, request: Mapping[str, object]) -> str:
        return self.run_counted(sport, request)[0]

    def run_counted(self, sport: str, request: Mapping[str, object]) -> tuple[str, int]:
        """Run a simulation, returning the output and the networks actually used."""
        try:
            year_value = request["tournamentYear"]
            raw_ids = request["networkIds"]
        except KeyError as error:
            raise ValidationError(
                "simulation requires networkIds and tournamentYear"
            ) from error
        if not isinstance(year_value, int) or isinstance(year_value, bool):
            raise ValidationError("tournamentYear must be an integer")
        year = year_value
        plugin = next(
            (
                item
                for item in self.plugins
                if item.sport_id.casefold() == sport.casefold()
                and item.tournament_year == year
            ),
            None,
        )
        if plugin is None or (
            self.plugin_available is not None and not self.plugin_available(plugin)
        ):
            raise ValidationError(f"no tournament plugin for year {year}")
        if not isinstance(raw_ids, (list, tuple)) or not raw_ids:
            raise ValidationError("networkIds must be a non-empty list")
        model_ids = tuple(sorted({str(model_id) for model_id in raw_ids}))
        if any(not model_id.strip() for model_id in model_ids):
            raise ValidationError("network IDs must not be empty")
        schema = self.registry.get(sport)
        correlation_id = str(uuid.uuid4())
        started = time.monotonic()
        self.status.start_run(RunType.SIMULATION, schema.sport_id, correlation_id)
        self.management.create(
            management_event_type=ManagementEventType.RUN_SIMULATION_START,
            sport=schema.sport_id,
            correlation_id=correlation_id,
            message=f"simulation started for {year}",
        )
        try:
            # Validate all inputs before running model inference.
            season = self.data.load_tournament_season(schema.sport_id, year)
            teams = _validate_season(season, schema, year)
            aggregated = {team: 0.0 for team in teams}
            team_names = sorted(teams)
            matrix = np.asarray([teams[name].features for name in team_names])
            valid_models = 0
            self.status.set_activity(correlation_id, "filtering")
            eligible_ids = self._eligible_model_ids(
                model_ids, schema, year, correlation_id
            )
            total = len(eligible_ids)
            loop_started = time.monotonic()
            for position, model_id in enumerate(eligible_ids, start=1):
                self.status.set_activity(
                    correlation_id, "scoring", Progress(position, total)
                )
                model_started = time.monotonic()
                try:
                    used = self._score_model(
                        model_id, schema, team_names, matrix, aggregated, correlation_id
                    )
                finally:
                    gc.collect()
                valid_models += int(used)
                now = time.monotonic()
                elapsed = now - loop_started
                remaining = elapsed / position * (total - position)
                logger.info(
                    "Simulation %s network %d of %d (%s) %s: network elapsed %s, "
                    "total elapsed %s, estimated remaining %s",
                    year,
                    position,
                    total,
                    model_id,
                    "used" if used else "skipped",
                    _format_duration(now - model_started),
                    _format_duration(elapsed),
                    _format_duration(remaining),
                )
            if valid_models == 0:
                raise ValidationError("no valid persisted models remain for simulation")
            self.status.set_activity(correlation_id, "ranking")
            output = _ranking_csv(aggregated)
        except Exception:
            self.status.end_run(correlation_id, Outcome.FAILED)
            try:
                self.management.create(
                    management_event_type=ManagementEventType.EXCEPTION,
                    sport=schema.sport_id,
                    correlation_id=correlation_id,
                    message=f"simulation failed for {year}",
                )
            finally:
                raise
        self.management.create(
            management_event_type=ManagementEventType.RUN_SIMULATION_END,
            sport=schema.sport_id,
            correlation_id=correlation_id,
            message=f"simulation completed for {year}",
            elapsed_time_millis=max(0, int((time.monotonic() - started) * 1000)),
            additional_context={"modelsUsed": valid_models},
        )
        self.status.end_run(correlation_id, Outcome.COMPLETED)
        if schema.sport_id.casefold() == "nfl" and self.nfl_playoff_results is not None:
            self._log_nfl_playoff_comparison(year, aggregated, valid_models)
        return output, valid_models

    def _log_nfl_playoff_comparison(
        self, year: int, scores: Mapping[str, float], networks_used: int
    ) -> None:
        assert self.nfl_playoff_results is not None
        try:
            games = self.nfl_playoff_results(year)
            if games is None:
                logger.info(
                    "NFL %s playoff comparison unavailable: playoff_results.csv "
                    "not found",
                    year,
                )
                return
            comparison = _nfl_playoff_comparison(scores, games)
        except ValidationError as error:
            logger.warning("NFL %s playoff comparison unavailable: %s", year, error)
            return
        logger.info(
            "NFL %s playoff comparison:\n  Networks used: %d\n%s",
            year,
            networks_used,
            comparison,
        )

    def _eligible_model_ids(
        self,
        model_ids: Sequence[str],
        schema: SportSchema,
        year: int,
        correlation_id: str,
    ) -> tuple[str, ...]:
        """Filter on manifest metadata only, before any model is loaded."""
        eligible: list[str] = []
        for model_id in model_ids:
            try:
                manifest = self.models.read_manifest(model_id, schema.sport_id)
            except (NotFoundError, RepositoryError) as error:
                self._warn(
                    correlation_id, schema.sport_id, model_id, str(error), log=False
                )
                continue
            if str(manifest.get("sport", "")).casefold() != schema.sport_id.casefold():
                self._warn(
                    correlation_id,
                    schema.sport_id,
                    model_id,
                    "sport mismatch",
                    log=False,
                )
                continue
            ineligible = _year_ineligibility(
                manifest, year, self.allow_evaluation_years_for_prediction
            )
            if ineligible is not None:
                self._warn(
                    correlation_id, schema.sport_id, model_id, ineligible, log=False
                )
                continue
            eligible.append(model_id)
        logger.info(
            "Simulation %s: %d of %d requested networks are eligible; %d dropped",
            year,
            len(eligible),
            len(model_ids),
            len(model_ids) - len(eligible),
        )
        if not eligible:
            message = (
                f"no valid networks available for the {year} {schema.sport_id} "
                f"simulation: none of the {len(model_ids)} requested networks "
                "passed validation"
            )
            logger.error("Simulation %s: %s", year, message)
            raise ValidationError(message)
        return tuple(eligible)

    def _score_model(
        self,
        model_id: str,
        schema: SportSchema,
        team_names: Sequence[str],
        matrix: NDArray[Any],
        aggregated: dict[str, float],
        correlation_id: str,
    ) -> bool:
        try:
            loaded = self.models.load(model_id, schema.sport_id, schema)
        except (NotFoundError, RepositoryError) as error:
            self._warn(correlation_id, schema.sport_id, model_id, str(error))
            return False
        model = loaded.model
        preprocessor = loaded.preprocessor
        prepared = preprocessor.transform(matrix.tolist())
        predictions = np.asarray(
            self.backend.predict_scores(model, prepared), dtype=np.float64
        )
        expected_shape = (len(team_names), schema.output_width)
        if predictions.shape != expected_shape or not np.isfinite(predictions).all():
            self._warn(
                correlation_id,
                schema.sport_id,
                model_id,
                "invalid prediction shape or non-finite score",
            )
            return False
        if (
            np.any(predictions < 0)
            or np.any(predictions > 1)
            or not np.allclose(predictions.sum(axis=1), 1.0, atol=1e-5)
        ):
            self._warn(
                correlation_id,
                schema.sport_id,
                model_id,
                "predictions are not valid class probabilities",
            )
            return False
        for index, team in enumerate(team_names):
            distance = sum(
                float(probability) * (class_index + self.distance_factor)
                for class_index, probability in enumerate(predictions[index])
            )
            aggregated[team] += distance
        return True

    def _warn(
        self,
        correlation_id: str,
        sport: str,
        model_id: str,
        reason: str,
        *,
        log: bool = True,
    ) -> None:
        self.management.create(
            management_event_type=ManagementEventType.EXCEPTION,
            sport=sport,
            correlation_id=correlation_id,
            message="tournament model skipped",
            additional_context={"networkId": model_id, "reason": reason},
        )
        if log:
            logger.warning("Simulation skipping network %s: %s", model_id, reason)


def _format_duration(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _manifest_years(manifest: Mapping[str, object], key: str) -> frozenset[int] | None:
    value = manifest.get(key)
    if not isinstance(value, (list, tuple)):
        return None
    if any(not isinstance(item, int) or isinstance(item, bool) for item in value):
        return None
    return frozenset(value)


def _year_ineligibility(
    manifest: Mapping[str, object], year: int, allow_evaluation_years: bool
) -> str | None:
    """Return the reason a model cannot predict ``year``, or None if it can.

    Mirrors the Java ``isValidYearForTournamentPrediction`` rule; missing or
    malformed year metadata fails safe as ineligible.
    """
    training = _manifest_years(manifest, "trainingYears")
    evaluation = _manifest_years(manifest, "evaluationYears")
    if training is None or evaluation is None:
        return "model manifest has missing or invalid training/evaluation years"
    if training & evaluation:
        return "training and evaluation years overlap"
    if year in training:
        return f"tournament year {year} is a training year"
    if year in evaluation and not allow_evaluation_years:
        return f"tournament year {year} is an evaluation year"
    return None


def _validate_season(
    season: Mapping[str, SeasonData], schema: SportSchema, year: int
) -> dict[str, SeasonData]:
    if not season:
        raise ValidationError(f"tournament season {year} has no team rows")
    result: dict[str, SeasonData] = {}
    for team, data in season.items():
        if (
            not team.strip()
            or data.team_name != team
            or data.year != year
            or data.sport.casefold() != schema.sport_id.casefold()
            or len(data.features) != schema.input_width
            or not np.isfinite(np.asarray(data.features, dtype=np.float64)).all()
        ):
            raise ValidationError(f"invalid tournament season row for {team!r}")
        if team in result:
            raise ValidationError(f"duplicate tournament team key: {team}")
        result[team] = data
    return dict(sorted(result.items()))


def _ranking_csv(scores: Mapping[str, float]) -> str:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("Rank", "Team Name", "Tournament Score"))
    ranked = _ranked_scores(scores)
    for rank, (team, score) in enumerate(ranked, start=1):
        if not np.isfinite(score):
            raise ValidationError(f"non-finite tournament score for {team}")
        writer.writerow((rank, team, f"{score:.4f}"))
    return stream.getvalue()


def _ranked_scores(scores: Mapping[str, float]) -> list[tuple[str, float]]:
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def _nfl_playoff_comparison(
    scores: Mapping[str, float], games: Sequence[PlayoffGame]
) -> str:
    ranks = {team: rank for rank, (team, _) in enumerate(_ranked_scores(scores), 1)}
    participants = {team for game in games for team in (game.winner, game.loser)}
    missing = sorted(participants.difference(ranks))
    if missing:
        raise ValidationError(
            "playoff teams missing from rankings: " + ", ".join(missing)
        )

    lines = _nfl_playoff_bracket(games, ranks)
    lines.extend(["", "  Separate retrospective accuracy (actual matchups):"])
    total_correct = 0
    for round_name in ROUNDS:
        round_games = [game for game in games if game.round == round_name]
        correct = sum(ranks[game.winner] < ranks[game.loser] for game in round_games)
        total_correct += correct
        lines.append(
            f"    {round_name}: {correct}/{len(round_games)} "
            f"({100 * correct / len(round_games):.1f}%)"
        )
    lines.append(
        f"    Overall: {total_correct}/{len(games)} "
        f"({100 * total_correct / len(games):.1f}%)"
    )
    count = len(participants)
    top = sum(ranks[team] <= count for team in participants)
    lines.append(f"  Playoff teams in top {count}: {top}/{count}")
    final = next(game for game in games if game.round == "SuperBowl")
    lines.append(f"  Champion: {final.winner} (rank {ranks[final.winner]})")
    lines.append(f"  Runner-up: {final.loser} (rank {ranks[final.loser]})")
    return "\n".join(lines)


def _nfl_playoff_bracket(
    games: Sequence[PlayoffGame], ranks: Mapping[str, int]
) -> list[str]:
    previous_games = {(game.round, game.winner): game for game in games}
    final = next(game for game in games if game.round == "SuperBowl")
    round_names = {
        "WildCard": "Wild Card",
        "Division": "Divisional",
        "ConfChamp": "Conference Championship",
        "SuperBowl": "Super Bowl",
    }
    actual_winners = {
        round_name: {game.winner for game in games if game.round == round_name}
        for round_name in ROUNDS
    }
    predictions: dict[tuple[str, str], tuple[str, str, str]] = {}
    correct = dict.fromkeys(ROUNDS, 0)
    total = dict.fromkeys(ROUNDS, 0)

    def pick(game: PlayoffGame) -> str:
        index = ROUNDS.index(game.round)
        entrants = []
        for team in (game.winner, game.loser):
            previous = previous_games.get((ROUNDS[index - 1], team)) if index else None
            entrants.append(pick(previous) if previous is not None else team)
        winner = min(entrants, key=ranks.__getitem__)
        predictions[(game.round, game.winner)] = (entrants[0], entrants[1], winner)
        total[game.round] += 1
        correct[game.round] += int(winner in actual_winners[game.round])
        return winner

    champion = pick(final)
    lines = [
        "  Predicted bracket (fixed-slot approximation; no NFL reseeding):",
        "  Slots are reconstructed from actual results, not known beforehand.",
        "  # = network rank; CORRECT/WRONG = team actually advanced that round.",
    ]

    def render(game: PlayoffGame, prefix: str, connector: str) -> None:
        first, second, winner = predictions[(game.round, game.winner)]
        result = "CORRECT" if winner in actual_winners[game.round] else "WRONG"
        lines.append(
            f"{prefix}{connector}{round_names[game.round]}: "
            f"{first} (#{ranks[first]}) vs {second} (#{ranks[second]}) "
            f"-> {winner} [{result}]"
        )
        index = ROUNDS.index(game.round)
        if index == 0:
            return
        previous_round = ROUNDS[index - 1]
        child_prefix = prefix + (
            "" if not connector else "   " if connector == "`- " else "|  "
        )
        for position, team in enumerate((game.winner, game.loser)):
            child_connector = "+- " if position == 0 else "`- "
            previous = previous_games.get((previous_round, team))
            if previous is None:
                lines.append(
                    f"{child_prefix}{child_connector}{team} "
                    f"(#{ranks[team]}): Wild Card bye"
                )
            else:
                render(previous, child_prefix, child_connector)

    render(final, "  ", "")
    lines.append(f"  Predicted champion: {champion} (rank {ranks[champion]})")
    lines.append("  Bracket picks actually advancing:")
    for round_name in ROUNDS:
        lines.append(
            f"    {round_names[round_name]}: {correct[round_name]}/{total[round_name]}"
        )
    lines.append(f"    Overall: {sum(correct.values())}/{sum(total.values())}")
    return lines
