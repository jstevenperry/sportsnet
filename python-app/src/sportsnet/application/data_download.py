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
NO_DATA_FILE = "NO_DATA"
ALL_SEASONS_TOKEN = "ALL"
ALL_SEASONS_FIRST_YEAR = 2000
MIN_SEASON_YEAR = 1900
MAX_SEASON_YEAR = 2100
_SPORT_PATTERN = re.compile(r"^[A-Za-z]+$")
_ABBREVIATION_PATTERN = re.compile(r"^[A-Za-z0-9]+$")
_TEAM_STRING_FIELDS = ("conference", "division", "location", "name", "full_name")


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
    season_type: int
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
                "seasonType": self.season_type,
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

    def start(self, sport: str, season: int, season_type: int = 2) -> DownloadJob:
        return self.start_seasons(sport, [season], season_type)

    def start_seasons(
        self, sport: str, seasons: Sequence[int], season_type: int = 2
    ) -> DownloadJob:
        if not _SPORT_PATTERN.fullmatch(sport):
            raise SportsnetError(f"invalid sport: {sport!r}")
        if not self._api_token:
            raise MissingApiTokenError("BALLDONTLIE_API_TOKEN is not set")
        with self._lock:
            if self._active_job_id is not None:
                raise ActiveDownloadJobError(self._active_job_id)
            job = DownloadJob(
                job_id=str(uuid.uuid4()),
                sport=sport,
                seasons=list(seasons),
                season_type=season_type,
            )
            self._jobs[job.job_id] = job
            self._active_job_id = job.job_id
            self._status.start_run(
                RunType.DOWNLOAD,
                sport,
                job.job_id,
                request_body={"seasons": list(seasons), "seasonType": season_type},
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
            "download job %s started sport=%s seasons=%s season_type=%d",
            job.job_id,
            job.sport,
            ",".join(str(season) for season in job.seasons),
            job.season_type,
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
        teams = _validate_teams(_parse_json(teams_response, None))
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
            differences = _teams_differences(existing, teams_response.content)
            if differences:
                archived = sport_data_dir / f"teams.json.{self._today():%Y%m%d}"
                _write_atomic(archived, existing)
                raise _StopRun(
                    f"teams data differs from existing {teams_path} "
                    f"(copy saved to {archived}): " + "; ".join(differences)
                )
            logger.info("teams data matches existing %s; file unchanged", teams_path)
        else:
            _write_atomic(teams_path, teams_response.content)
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
        api_sport = job.sport.lower()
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
            params = (
                ("seasons[]", str(season)),
                ("team_ids[]", str(team_id)),
                ("season_types[]", str(job.season_type)),
            )
            response = self._request(
                job,
                client,
                f"/{api_sport}/v1/games",
                params,
                f"season={season} team_id={team_id} abbreviation={abbreviation}",
            )
            if response is None:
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
            payload = _parse_json(response, abbreviation)
            _validate_games(
                payload,
                abbreviation,
                season,
                job.season_type,
            )
            logger.info("validation passed check=games team=%s", abbreviation)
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
            _write_atomic(path, response.content)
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


def _validate_team_object(team_obj: dict[str, Any], team: str | None) -> None:
    _require(team_obj, "id", int, team=team)
    _require(team_obj, "abbreviation", str, team=team)
    for name in _TEAM_STRING_FIELDS:
        _require(team_obj, name, str, team=team)


def _validate_teams(body: dict[str, Any]) -> list[tuple[int, str]]:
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
        _validate_team_object(item, None)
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


def _validate_games(
    body: dict[str, Any], team: str, season: int, season_type: int
) -> None:
    data = body.get("data")
    if not isinstance(data, list):
        raise _ValidationFailure(team, "data_array", "data must be an array")
    if not isinstance(body.get("meta"), dict):
        raise _ValidationFailure(team, "meta_object", "meta must be an object")
    expect_postseason = season_type == SEASON_TYPE_POSTSEASON
    for index, game in enumerate(data):
        if not isinstance(game, dict):
            raise _ValidationFailure(
                team, "game_object", f"game {index} is not an object"
            )
        _require(game, "id", int, team=team)
        _require(game, "date", str, team=team)
        _require(game, "status", str, team=team)
        _require(game, "venue", str, team=team, nullable=True)
        _require(game, "summary", str, team=team, nullable=True)
        _require(game, "week", int, team=team, nullable=True)
        for score in ("home_team_score", "visitor_team_score"):
            _require(game, score, int, team=team, nullable=True)
        for quarter in ("q1", "q2", "q3", "q4", "ot"):
            for side in ("home_team", "visitor_team"):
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
        _validate_team_object(home_team, team)
        _validate_team_object(visitor_team, team)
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
