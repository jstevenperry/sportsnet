"""Background job that downloads season game data from the balldontlie API."""

import json
import logging
import re
import threading
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Any

import httpx

from sportsnet.adapters.balldontlie import (
    BALLDONTLIE_BASE_URL,
    BalldontlieClient,
    RequestThrottle,
)
from sportsnet.domain.errors import (
    ConflictError,
    NotFoundError,
    SportsnetError,
    ValidationError,
)
from sportsnet.status import Outcome, Progress, RunType, StatusService

logger = logging.getLogger(__name__)

LISTED_STATUS_CODES = frozenset({400, 401, 404, 406, 429, 500, 503})
MAX_RETRIES = 2
SEASON_TYPE_POSTSEASON = 3
NBA_SEASON_TYPE_POSTSEASON = {
    "preseason": False,
    "regular": False,
    "ist": False,
    "playin": True,
    "playoffs": True,
}
NO_DATA_FILE = "NO_DATA"
ALL_SEASONS_TOKEN = "ALL"
ALL_SEASONS_FIRST_YEAR = 2000
MIN_SEASON_YEAR = 1900
MAX_SEASON_YEAR = 2100
_SPORT_PATTERN = re.compile(r"^[A-Za-z]+$")
_ABBREVIATION_PATTERN = re.compile(r"^[A-Za-z0-9]+$")


@dataclass(frozen=True)
class _SportRules:
    team_string_fields: tuple[str, ...]
    game_fields: tuple[tuple[str, type], ...]
    side_keys: tuple[str, str]
    period_names: tuple[str, ...]
    active_team_ids: frozenset[int] | None = None
    page_size: int | None = None
    skip_postseason_mismatch: bool = False


_NFL_RULES = _SportRules(
    team_string_fields=("conference", "division", "location", "name", "full_name"),
    game_fields=(("venue", str), ("summary", str), ("week", int)),
    side_keys=("home_team", "visitor_team"),
    period_names=("q1", "q2", "q3", "q4", "ot"),
)
_NBA_RULES = _SportRules(
    team_string_fields=("conference", "division", "city", "name", "full_name"),
    game_fields=(),
    side_keys=("home", "visitor"),
    period_names=("q1", "q2", "q3", "q4", "ot1", "ot2", "ot3"),
    active_team_ids=frozenset(range(1, 31)),
    page_size=100,
    skip_postseason_mismatch=True,
)


def _rules_for(sport: str) -> _SportRules:
    return _NBA_RULES if sport.upper() == "NBA" else _NFL_RULES


def resolve_season_type(sport: str, season_type: int | str | None) -> int | str:
    """Return the season type in the form the sport's API expects.

    NBA takes a name (for example "regular"). NFL takes an integer.
    """
    if sport.upper() == "NBA":
        if season_type is None:
            return "regular"
        if isinstance(season_type, str) and season_type in NBA_SEASON_TYPE_POSTSEASON:
            return season_type
        raise ValidationError(
            f"invalid NBA season type: {season_type!r} "
            f"(expected one of {', '.join(NBA_SEASON_TYPE_POSTSEASON)})"
        )
    if season_type is None:
        return 2
    if isinstance(season_type, str) and season_type.isdigit():
        season_type = int(season_type)
    if isinstance(season_type, int) and not isinstance(season_type, bool):
        if season_type >= 1:
            return season_type
    raise ValidationError(f"invalid NFL season type: {season_type!r}")


def resolve_season_types(
    sport: str, season_type: int | str | Sequence[int | str] | None
) -> tuple[int | str, ...]:
    """Return one or more season types, each in the form the sport's API expects.

    A string may hold comma-separated types (for example "regular,playoffs").
    """
    if season_type is None:
        return (resolve_season_type(sport, None),)
    if isinstance(season_type, str):
        parts: list[int | str] = list(season_type.split(","))
    elif isinstance(season_type, (int, str)):
        parts = [season_type]
    else:
        parts = list(season_type)
    resolved = tuple(resolve_season_type(sport, part) for part in parts)
    if len(set(resolved)) != len(resolved):
        raise ValidationError(f"duplicate season type in {season_type!r}")
    return resolved


def _expected_postseason(season_type: int | str) -> bool:
    if isinstance(season_type, str):
        return NBA_SEASON_TYPE_POSTSEASON[season_type]
    return season_type == SEASON_TYPE_POSTSEASON


def _drop_postseason_mismatches(
    body: dict[str, Any], expect_postseason: bool, rules: _SportRules
) -> tuple[dict[str, Any], list[Any]]:
    """Remove games whose postseason flag contradicts the requested season type.

    Only games with a boolean flag are removed. Other malformed games are left
    for validation to reject.
    """
    data = body.get("data")
    if not rules.skip_postseason_mismatch or not isinstance(data, list):
        return body, []
    kept: list[Any] = []
    dropped: list[Any] = []
    for game in data:
        flag = game.get("postseason") if isinstance(game, dict) else None
        if isinstance(flag, bool) and flag != expect_postseason:
            dropped.append(game.get("id"))
        else:
            kept.append(game)
    if not dropped:
        return body, []
    return {**body, "data": kept}, dropped


def _filter_active_teams(body: dict[str, Any], rules: _SportRules) -> dict[str, Any]:
    data = body.get("data")
    if rules.active_team_ids is None or not isinstance(data, list):
        return body
    kept = [
        item
        for item in data
        if isinstance(item, dict)
        and isinstance(item.get("id"), int)
        and item["id"] in rules.active_team_ids
    ]
    return {**body, "data": kept}


class MissingApiTokenError(SportsnetError):
    code = "missing_api_token"


class ActiveDownloadJobError(ConflictError):
    def __init__(self, active_job_id: str) -> None:
        super().__init__("a balldontlie download job is already running")
        self.active_job_id = active_job_id


class JobState(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    COMPLETED_WITH_ERRORS = "completed_with_errors"
    FAILED = "failed"
    CANCELLED = "cancelled"


def format_elapsed(seconds: float) -> str:
    """Render a duration as HH:MM:SS, rounding to the nearest second."""
    total = round(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def _outcome_for(state: "JobState") -> Outcome:
    if state is JobState.CANCELLED:
        return Outcome.CANCELLED
    if state is JobState.FAILED:
        return Outcome.FAILED
    return Outcome.COMPLETED


def _result_message(job: "DownloadJob", outcome: Outcome) -> str:
    if outcome is Outcome.CANCELLED:
        return f"Cancelled. {job.files_written} files written."
    if outcome is Outcome.FAILED:
        return f"Stopped. {job.last_error or 'unknown error'}"
    return (
        f"Finished. {job.files_written} files written, "
        f"{job.failed_requests} failed requests."
    )


def parse_seasons(raw: str, today: date) -> list[int]:
    """Parse a comma-separated list of years, or the special value ALL.

    ALL expands to every year from ALL_SEASONS_FIRST_YEAR through ``today.year``.
    """
    if raw == ALL_SEASONS_TOKEN:
        return list(range(ALL_SEASONS_FIRST_YEAR, today.year + 1))
    seasons: list[int] = []
    for part in raw.split(","):
        if not part.isdigit():
            raise ValidationError(
                f"season must be comma-separated years or {ALL_SEASONS_TOKEN}: {raw!r}"
            )
        year = int(part)
        if not MIN_SEASON_YEAR <= year <= MAX_SEASON_YEAR:
            raise ValidationError(f"season year out of range: {year}")
        if year in seasons:
            raise ValidationError(f"duplicate season: {year}")
        seasons.append(year)
    return seasons


@dataclass
class DownloadJob:
    job_id: str
    sport: str
    seasons: list[int]
    season_types: tuple[int | str, ...]
    state: JobState = JobState.RUNNING
    files_written: int = 0
    failed_requests: int = 0
    failed_teams: list[dict[str, object]] = field(default_factory=list)
    last_error: str | None = None
    elapsed_seconds: float = 0.0
    started_at: float = 0.0
    finished_at: float | None = None
    progress_current: int = 0
    progress_total: int = 0
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def to_dict(self) -> dict[str, object]:
        with self._lock:
            return {
                "jobId": self.job_id,
                "state": self.state.value,
                "sport": self.sport,
                "seasons": list(self.seasons),
                "seasonTypes": list(self.season_types),
                "filesWritten": self.files_written,
                "failedRequests": self.failed_requests,
                "failedTeams": [dict(entry) for entry in self.failed_teams],
                "lastError": self.last_error,
                "elapsedSeconds": self.elapsed_seconds,
                "progress": {
                    "current": self.progress_current,
                    "total": self.progress_total,
                },
            }


class _StopRun(Exception):
    """A response requires the entire job to stop."""


class _Cancelled(Exception):
    """The job was cancelled before its next request."""


class _ValidationFailure(Exception):
    def __init__(self, team: str | None, check: str, reason: str) -> None:
        self.team = team
        self.check = check
        self.reason = reason
        prefix = f"team={team} " if team else ""
        super().__init__(f"{prefix}check={check} reason={reason}")


class DownloadService:
    def __init__(
        self,
        *,
        resource_root: Path,
        api_token: str | None,
        throttle: RequestThrottle,
        base_url: str = BALLDONTLIE_BASE_URL,
        transport: httpx.BaseTransport | None = None,
        today: Callable[[], date] = date.today,
        clock: Callable[[], float] = time.monotonic,
        status: StatusService | None = None,
    ) -> None:
        self._resource_root = resource_root
        self._api_token = api_token
        self._throttle = throttle
        self._transport = transport
        self._base_url = base_url
        self._today = today
        self._clock = clock
        self._status = status if status is not None else StatusService()
        self._lock = threading.Lock()
        self._active_job_id: str | None = None
        self._jobs: dict[str, DownloadJob] = {}

    def parse_seasons(self, raw: str) -> list[int]:
        return parse_seasons(raw, self._today())

    def start(
        self, sport: str, season: int, season_type: int | str | None = None
    ) -> DownloadJob:
        return self.start_seasons(sport, [season], season_type)

    def start_seasons(
        self,
        sport: str,
        seasons: Sequence[int],
        season_type: int | str | Sequence[int | str] | None = None,
    ) -> DownloadJob:
        if not _SPORT_PATTERN.fullmatch(sport):
            raise SportsnetError(f"invalid sport: {sport!r}")
        season_types = resolve_season_types(sport, season_type)
        if not self._api_token:
            raise MissingApiTokenError("BALLDONTLIE_API_TOKEN is not set")
        with self._lock:
            if self._active_job_id is not None:
                raise ActiveDownloadJobError(self._active_job_id)
            job = DownloadJob(
                job_id=str(uuid.uuid4()),
                sport=sport,
                seasons=list(seasons),
                season_types=season_types,
            )
            self._jobs[job.job_id] = job
            self._active_job_id = job.job_id
            self._status.start_run(
                RunType.DOWNLOAD,
                sport,
                job.job_id,
                request_body={
                    "seasons": list(seasons),
                    "seasonTypes": list(season_types),
                },
            )
        thread = threading.Thread(
            target=self._run,
            args=(job,),
            name=f"balldontlie-download-{job.job_id}",
            daemon=True,
        )
        thread.start()
        return job

    def get(self, job_id: str) -> DownloadJob:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"download job {job_id} was not found")
        return job

    def cancel(self, job_id: str) -> bool:
        """Request cancellation of the active job. Returns False if it is not active."""
        with self._lock:
            if self._active_job_id != job_id:
                return False
            job = self._jobs[job_id]
        job._cancel.set()
        return True

    def _run(self, job: DownloadJob) -> None:
        job.started_at = self._clock()
        logger.info(
            "download job %s started sport=%s seasons=%s season_types=%s",
            job.job_id,
            job.sport,
            ",".join(str(season) for season in job.seasons),
            job.season_types,
        )
        client = BalldontlieClient(
            api_token=self._api_token or "",
            throttle=self._throttle,
            base_url=self._base_url,
            transport=self._transport,
        )
        try:
            self._download(job, client)
            with job._lock:
                job.state = (
                    JobState.SUCCEEDED
                    if job.failed_requests == 0
                    else JobState.COMPLETED_WITH_ERRORS
                )
        except _Cancelled:
            with job._lock:
                job.state = JobState.CANCELLED
            logger.warning("download job %s cancelled", job.job_id)
        except (_StopRun, _ValidationFailure) as error:
            with job._lock:
                job.last_error = str(error)
                job.state = JobState.FAILED
            logger.error("download job %s stopped: %s", job.job_id, error)
        except Exception as error:
            with job._lock:
                job.last_error = f"unexpected error: {type(error).__name__}"
                job.state = JobState.FAILED
            logger.exception("download job %s failed unexpectedly", job.job_id)
        finally:
            client.close()
            with job._lock:
                job.finished_at = self._clock()
                job.elapsed_seconds = job.finished_at - job.started_at
            outcome = _outcome_for(job.state)
            try:
                self._status.set_result(job.job_id, _result_message(job, outcome))
                self._status.end_run(job.job_id, outcome)
            except KeyError:
                logger.warning(
                    "download job %s is not registered in status", job.job_id
                )
            with self._lock:
                self._active_job_id = None
            logger.info(
                "download job %s finished state=%s files_written=%d failed_requests=%d "
                "elapsed=%s failed_teams=%s",
                job.job_id,
                job.state.value,
                job.files_written,
                job.failed_requests,
                format_elapsed(job.elapsed_seconds),
                ",".join(
                    f"{entry['season']}:{entry['abbreviation']}"
                    for entry in job.failed_teams
                )
                or "none",
            )

    def _download(self, job: DownloadJob, client: BalldontlieClient) -> None:
        api_sport = job.sport.lower()
        sport_data_dir = self._resource_root / job.sport.upper() / "data"
        sport_data_dir.mkdir(parents=True, exist_ok=True)

        teams_response = self._request(
            job, client, f"/{api_sport}/v1/teams", (), "context=teams"
        )
        if teams_response is None:
            raise _StopRun(f"teams request failed after retries: {job.last_error}")
        rules = _rules_for(job.sport)
        teams_body = _parse_json(teams_response, None)
        filtered_body = _filter_active_teams(teams_body, rules)
        teams = _validate_teams(filtered_body, rules)
        teams_content = (
            teams_response.content
            if filtered_body is teams_body
            else json.dumps(filtered_body).encode()
        )
        with job._lock:
            job.progress_total = len(teams) * len(job.seasons)
        logger.info(
            "validation passed check=teams teams=%d team_list=%s",
            len(teams),
            [[team_id, abbreviation] for team_id, abbreviation in teams],
        )

        teams_path = sport_data_dir / "teams.json"
        if teams_path.exists():
            existing = teams_path.read_bytes()
            differences = _teams_differences(existing, teams_content)
            if differences:
                archived = sport_data_dir / f"teams.json.{self._today():%Y%m%d}"
                _write_atomic(archived, existing)
                raise _StopRun(
                    f"teams data differs from existing {teams_path} "
                    f"(copy saved to {archived}): " + "; ".join(differences)
                )
            logger.info("teams data matches existing %s; file unchanged", teams_path)
        else:
            _write_atomic(teams_path, teams_content)
            with job._lock:
                job.files_written += 1
            logger.info("wrote file %s", teams_path)

        for season in job.seasons:
            self._download_season(job, client, season, teams)

    def _download_season(
        self,
        job: DownloadJob,
        client: BalldontlieClient,
        season: int,
        teams: list[tuple[int, str]],
    ) -> None:
        rules = _rules_for(job.sport)
        season_dir = self._resource_root / job.sport.upper() / "data" / str(season)
        season_dir.mkdir(parents=True, exist_ok=True)

        if (season_dir / NO_DATA_FILE).exists():
            logger.info("skipping season=%d NO_DATA marker present", season)
            with job._lock:
                job.progress_current += len(teams)
            self._status.set_activity(
                job.job_id,
                f"Season {season}: skipped (NO_DATA)",
                Progress(current=job.progress_current, total=job.progress_total),
            )
            return

        season_has_data = False
        for team_id, abbreviation in teams:
            if job._cancel.is_set():
                raise _Cancelled()
            with job._lock:
                job.progress_current += 1
            self._status.set_activity(
                job.job_id,
                f"Season {season}: fetching games for {abbreviation}",
                Progress(current=job.progress_current, total=job.progress_total),
            )
            checked: list[tuple[dict[str, Any], bytes | None]] = []
            for season_type in job.season_types:
                fetched = self._fetch_game_pages(
                    job, client, season, team_id, abbreviation, rules, season_type
                )
                if fetched is None:
                    break
                checked.append(
                    _check_games(fetched, season, abbreviation, season_type, rules)
                )
            if len(checked) != len(job.season_types):
                with job._lock:
                    job.failed_teams.append(
                        {
                            "season": season,
                            "teamId": team_id,
                            "abbreviation": abbreviation,
                            "error": job.last_error,
                        }
                    )
                continue
            payload, raw_content = _merge_game_payloads(checked)
            if not payload["data"]:
                logger.info(
                    "no games returned season=%d team_id=%d abbreviation=%s",
                    season,
                    team_id,
                    abbreviation,
                )
                continue
            season_has_data = True
            path = season_dir / f"games_{abbreviation}.json"
            if path.exists():
                archive_dir = season_dir / "archive"
                archive_dir.mkdir(parents=True, exist_ok=True)
                archived = (
                    archive_dir / f"games_{abbreviation}.json.{self._today():%Y%m%d}"
                )
                path.replace(archived)
                logger.info("renamed existing file to %s", archived)
            content = (
                raw_content if raw_content is not None else json.dumps(payload).encode()
            )
            _write_atomic(path, content)
            with job._lock:
                job.files_written += 1
            logger.info(
                "games downloaded season=%d team_id=%d abbreviation=%s games=%d",
                season,
                team_id,
                abbreviation,
                len(payload["data"]),
            )

        if not season_has_data:
            _write_atomic(
                season_dir / NO_DATA_FILE,
                f"No game data returned by provider for season {season}.\n".encode(),
            )
            logger.info(
                "no games for any team; wrote %s season=%d", NO_DATA_FILE, season
            )

    def _fetch_game_pages(
        self,
        job: DownloadJob,
        client: BalldontlieClient,
        season: int,
        team_id: int,
        abbreviation: str,
        rules: _SportRules,
        season_type: int | str,
    ) -> tuple[dict[str, Any], bytes | None] | None:
        """Return the combined games body and, for a single page, its raw bytes.

        Follows meta.next_cursor until it is null. Returns None when a request fails.
        """
        api_sport = job.sport.lower()
        data: list[Any] = []
        seen_cursors: set[int] = set()
        cursor: int | None = None
        while True:
            params = (
                ("seasons[]", str(season)),
                ("team_ids[]", str(team_id)),
                ("season_types[]", str(season_type)),
            )
            if rules.page_size is not None:
                params += (("per_page", str(rules.page_size)),)
            if cursor is not None:
                params += (("cursor", str(cursor)),)
            response = self._request(
                job,
                client,
                f"/{api_sport}/v1/games",
                params,
                f"season={season} team_id={team_id} abbreviation={abbreviation}",
            )
            if response is None:
                return None
            body = _parse_json(response, abbreviation)
            page_data = body.get("data")
            if not isinstance(page_data, list):
                raise _ValidationFailure(
                    abbreviation, "data_array", "data must be an array"
                )
            meta = body.get("meta")
            if not isinstance(meta, dict):
                raise _ValidationFailure(
                    abbreviation, "meta_object", "meta must be an object"
                )
            data.extend(page_data)
            next_cursor = meta.get("next_cursor")
            if next_cursor is None:
                if cursor is None:
                    return body, response.content
                return {"data": data, "meta": {**meta, "next_cursor": None}}, None
            if not isinstance(next_cursor, int) or next_cursor in seen_cursors:
                raise _ValidationFailure(
                    abbreviation,
                    "meta_next_cursor",
                    f"cursor {next_cursor} repeats; pagination cannot advance",
                )
            seen_cursors.add(next_cursor)
            cursor = next_cursor
            logger.info(
                "fetching page season=%d abbreviation=%s cursor=%d",
                season,
                abbreviation,
                cursor,
            )

    def _request(
        self,
        job: DownloadJob,
        client: BalldontlieClient,
        path: str,
        params: tuple[tuple[str, str], ...],
        context: str,
    ) -> httpx.Response | None:
        attempts = MAX_RETRIES + 1
        query = " ".join(f"{key}={value}" for key, value in params)
        scope = f"{context} path={path} query={query}".rstrip()
        failure = ""
        for attempt in range(1, attempts + 1):
            if job._cancel.is_set():
                raise _Cancelled()
            try:
                response = client.get(path, params)
            except httpx.TransportError as error:
                failure = f"{type(error).__name__}: {error} {scope}"
                logger.warning(
                    "request failed attempt=%d/%d %s error=%s",
                    attempt,
                    attempts,
                    scope,
                    failure,
                )
                continue
            url = str(response.request.url)
            logger.info(
                "request %s attempt=%d status=%d", path, attempt, response.status_code
            )
            if 200 <= response.status_code < 300:
                return response
            message = _provider_message(response)
            if response.status_code in LISTED_STATUS_CODES:
                with job._lock:
                    job.failed_requests += 1
                raise _StopRun(
                    f"HTTP {response.status_code} {scope} url={url} message={message}"
                )
            failure = f"HTTP {response.status_code} {scope} url={url} message={message}"
        with job._lock:
            job.failed_requests += 1
            job.last_error = failure
        logger.error(
            "request failed after %d attempts: %s",
            attempts,
            failure,
        )
        return None


def _provider_message(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:200]
    if isinstance(body, dict):
        for key in ("message", "error"):
            if isinstance(body.get(key), str):
                return str(body[key])[:200]
    return response.text[:200]


def _parse_json(response: httpx.Response, team: str | None) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError as error:
        raise _ValidationFailure(
            team, "json", f"body is not valid JSON: {error}"
        ) from error
    if not isinstance(body, dict):
        raise _ValidationFailure(team, "json_object", "body is not a JSON object")
    return body


def _require(
    record: dict[str, Any],
    field_name: str,
    expected: type,
    *,
    team: str | None,
    nullable: bool = False,
) -> Any:
    if field_name not in record:
        raise _ValidationFailure(team, f"field:{field_name}", "field is missing")
    value = record[field_name]
    if value is None and nullable:
        return None
    is_bool = isinstance(value, bool)
    matches = isinstance(value, expected) and not (expected is int and is_bool)
    if not matches:
        raise _ValidationFailure(
            team,
            f"field:{field_name}",
            f"expected {expected.__name__}, found {type(value).__name__}",
        )
    return value


def _validate_team_object(
    team_obj: dict[str, Any], team: str | None, rules: _SportRules
) -> None:
    _require(team_obj, "id", int, team=team)
    _require(team_obj, "abbreviation", str, team=team)
    for name in rules.team_string_fields:
        _require(team_obj, name, str, team=team)


def _validate_teams(body: dict[str, Any], rules: _SportRules) -> list[tuple[int, str]]:
    data = body.get("data")
    if not isinstance(data, list) or not data:
        raise _ValidationFailure(None, "data_array", "data must be a non-empty array")
    seen_ids: set[int] = set()
    seen_abbreviations: set[str] = set()
    teams: list[tuple[int, str]] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise _ValidationFailure(
                None, "team_object", f"item {index} is not an object"
            )
        _validate_team_object(item, None, rules)
        team_id = int(item["id"])
        abbreviation = str(item["abbreviation"])
        if not _ABBREVIATION_PATTERN.fullmatch(abbreviation):
            raise _ValidationFailure(
                abbreviation, "abbreviation", "must contain only letters and digits"
            )
        if team_id in seen_ids:
            raise _ValidationFailure(
                abbreviation, "unique_id", f"duplicate id {team_id}"
            )
        if abbreviation in seen_abbreviations:
            raise _ValidationFailure(
                abbreviation, "unique_abbreviation", "duplicate abbreviation"
            )
        seen_ids.add(team_id)
        seen_abbreviations.add(abbreviation)
        teams.append((team_id, abbreviation))
    return teams


def _check_games(
    fetched: tuple[dict[str, Any], bytes | None],
    season: int,
    abbreviation: str,
    season_type: int | str,
    rules: _SportRules,
) -> tuple[dict[str, Any], bytes | None]:
    """Drop mismatched postseason games, validate, and keep raw bytes if unchanged."""
    payload, raw_content = fetched
    expect_postseason = _expected_postseason(season_type)
    payload, dropped_game_ids = _drop_postseason_mismatches(
        payload, expect_postseason, rules
    )
    if dropped_game_ids:
        logger.warning(
            "skipped postseason-flagged games season=%d abbreviation=%s game_ids=%s",
            season,
            abbreviation,
            dropped_game_ids,
        )
    _validate_games(payload, abbreviation, season, expect_postseason, rules)
    logger.info("validation passed check=games team=%s", abbreviation)
    return payload, None if dropped_game_ids else raw_content


def _merge_game_payloads(
    parts: list[tuple[dict[str, Any], bytes | None]],
) -> tuple[dict[str, Any], bytes | None]:
    """Combine one team's games across season types.

    Raw bytes are kept only when a single season type was fetched.
    """
    if len(parts) == 1:
        return parts[0]
    data = [game for payload, _ in parts for game in payload["data"]]
    return {"data": data, "meta": parts[-1][0]["meta"]}, None


def _validate_games(
    body: dict[str, Any],
    team: str,
    season: int,
    expect_postseason: bool,
    rules: _SportRules,
) -> None:
    data = body.get("data")
    if not isinstance(data, list):
        raise _ValidationFailure(team, "data_array", "data must be an array")
    meta = body.get("meta")
    if not isinstance(meta, dict):
        raise _ValidationFailure(team, "meta_object", "meta must be an object")
    for index, game in enumerate(data):
        if not isinstance(game, dict):
            raise _ValidationFailure(
                team, "game_object", f"game {index} is not an object"
            )
        _require(game, "id", int, team=team)
        _require(game, "date", str, team=team)
        _require(game, "status", str, team=team)
        for field_name, expected in rules.game_fields:
            _require(game, field_name, expected, team=team, nullable=True)
        for score in ("home_team_score", "visitor_team_score"):
            _require(game, score, int, team=team, nullable=True)
        for quarter in rules.period_names:
            for side in rules.side_keys:
                _require(game, f"{side}_{quarter}", int, team=team, nullable=True)
        season_value = _require(game, "season", int, team=team)
        if season_value != season:
            raise _ValidationFailure(
                team, "season", f"expected {season}, found {season_value}"
            )
        postseason = _require(game, "postseason", bool, team=team)
        if postseason != expect_postseason:
            raise _ValidationFailure(
                team,
                "postseason",
                f"expected {expect_postseason}, found {postseason}",
            )
        home_team = game.get("home_team")
        visitor_team = game.get("visitor_team")
        if not isinstance(home_team, dict):
            raise _ValidationFailure(team, "home_team", "must be an object")
        if not isinstance(visitor_team, dict):
            raise _ValidationFailure(team, "visitor_team", "must be an object")
        _validate_team_object(home_team, team, rules)
        _validate_team_object(visitor_team, team, rules)
        participants = {
            home_team["abbreviation"],
            visitor_team["abbreviation"],
        }
        if team not in participants:
            raise _ValidationFailure(
                team,
                "team_participant",
                "requested team is not home_team or visitor_team",
            )


def _teams_differences(existing: bytes, current: bytes) -> list[str]:
    """Describe how the team list in the existing file differs from the response.

    Only the "data" team entries are compared. Top-level keys such as "meta"
    are ignored because the provider may change them.
    """
    try:
        old_payload = json.loads(existing)
    except ValueError as error:
        return [f"existing file is not valid JSON ({error})"]
    new_payload = json.loads(current)

    old_teams = _teams_by_id(old_payload)
    new_teams = _teams_by_id(new_payload)
    details: list[str] = []
    for team_id in sorted(old_teams.keys() - new_teams.keys()):
        details.append(f"team {team_id} only in existing file")
    for team_id in sorted(new_teams.keys() - old_teams.keys()):
        details.append(f"team {team_id} only in current response")
    for team_id in sorted(old_teams.keys() & new_teams.keys()):
        old_team, new_team = old_teams[team_id], new_teams[team_id]
        for key in sorted(old_team.keys() | new_team.keys()):
            if old_team.get(key) != new_team.get(key):
                details.append(
                    f"team {team_id} {key}: "
                    f"{old_team.get(key)!r} -> {new_team.get(key)!r}"
                )
    return details


def _teams_by_id(payload: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        return {}
    return {
        json.dumps(item.get("id")): item
        for item in payload["data"]
        if isinstance(item, dict)
    }


def _write_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
