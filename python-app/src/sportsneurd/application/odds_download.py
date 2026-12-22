"""Download today's betting odds from The Odds API into the resource root."""

import json
import logging
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from sportsneurd.domain.errors import SportsneurdError, ValidationError
from sportsneurd.status import Outcome, RunType, StatusService

ODDS_API_BASE_URL = "https://api.the-odds-api.com"
ODDS_SPORTS_FILE_NAME = "TheOddsAPI_Sports.json"
ODDS_REQUEST_TIMEOUT_SECONDS = 30.0
ODDS_REQUEST_PARAMS = {
    "regions": "us",
    "markets": "h2h",
    "bookmakers": "draftkings",
    "oddsFormat": "american",
    "dateFormat": "iso",
    "includeLinks": "true",
    "includeSids": "true",
}
NO_ODDS_AVAILABLE = "NO ODDS AVAILABLE"
CENTRAL_TIME = ZoneInfo("America/Chicago")

# httpx logs full request URLs at INFO, and the API key is sent in the query string.
logging.getLogger("httpx").setLevel(logging.WARNING)

_SPORT_PATTERN = re.compile(r"^[A-Za-z]+$")

# SportsNeurd sport code -> The Odds API sport key. Absent sports are not fetched.
ODDS_SPORT_KEYS: dict[str, str] = {
    "CFB": "americanfootball_ncaaf",
    "NBA": "basketball_nba",
    "NCAABB": "basketball_ncaab",
    "NFL": "americanfootball_nfl",
}


class MissingOddsApiKeyError(SportsneurdError):
    code = "missing_odds_api_key"


class OddsApiError(Exception):
    """The Odds API call or response could not be used."""


@dataclass(frozen=True)
class OddsDownloadResult:
    job_id: str
    sport: str
    outcome: Outcome
    message: str

    def to_dict(self) -> dict[str, object]:
        return {
            "jobId": self.job_id,
            "sport": self.sport,
            "outcome": self.outcome.value,
            "message": self.message,
        }


def _local_today() -> date:
    return datetime.now(CENTRAL_TIME).date()


class OddsDownloadService:
    def __init__(
        self,
        *,
        resource_root: Path,
        api_key: str | None,
        transport: httpx.BaseTransport | None = None,
        today: Callable[[], date] = _local_today,
        status: StatusService | None = None,
    ) -> None:
        self._resource_root = resource_root
        self._api_key = api_key
        self._transport = transport
        self._today = today
        self._status = status if status is not None else StatusService()

    def download(self, sport: str) -> OddsDownloadResult:
        if not _SPORT_PATTERN.fullmatch(sport):
            raise ValidationError(f"invalid sport: {sport!r}")
        if not self._api_key:
            raise MissingOddsApiKeyError("SPORTSNEURD_THEODDSAPI_KEY is not set")
        code = sport.upper()
        job_id = str(uuid.uuid4())
        outcome, message = Outcome.FAILED, "Stopped. unexpected error"
        self._status.start_run(RunType.ODDS_DOWNLOAD, code, job_id)
        try:
            outcome, message = self._run(code)
        except OddsApiError as error:
            outcome, message = Outcome.FAILED, f"Stopped. {error}"
        finally:
            self._status.set_result(job_id, message)
            self._status.end_run(job_id, outcome)
        return OddsDownloadResult(job_id, code, outcome, message)

    def _run(self, code: str) -> tuple[Outcome, str]:
        odds_key = ODDS_SPORT_KEYS.get(code)
        if odds_key is None or odds_key not in self._sport_keys():
            return Outcome.FAILED, f"NO ODDS SPORT KEY FOR {code}"

        path = self._odds_path(code)
        _, events = self._get(f"/v4/sports/{odds_key}/odds", dict(ODDS_REQUEST_PARAMS))
        if path.exists():
            current = _latest_update(_parse_list(path.read_bytes(), path.name))
            incoming = _latest_update(events)
            if current is not None and (incoming is None or incoming <= current):
                return Outcome.COMPLETED, (
                    f"Kept existing odds file {path.name}; the response is not newer."
                )
            self._archive(path)
        if not events:
            _write_atomic(path, _pretty(events))
            return Outcome.COMPLETED, NO_ODDS_AVAILABLE
        _write_atomic(path, _pretty(events))
        return (
            Outcome.COMPLETED,
            f"Finished. {len(events)} events written to {path.name}.",
        )

    def _archive(self, path: Path) -> None:
        archive_dir = path.parent / "archive"
        archive_dir.mkdir(exist_ok=True)
        stamp = datetime.now(CENTRAL_TIME).strftime("%H%M%S")
        (archive_dir / f"{path.stem}_{stamp}{path.suffix}").write_bytes(
            path.read_bytes()
        )

    def _sport_keys(self) -> set[str]:
        path = self._resource_root / ODDS_SPORTS_FILE_NAME
        if path.exists():
            sports = _parse_list(path.read_bytes(), path.name)
        else:
            _, sports = self._get("/v4/sports/", {})
            _write_atomic(path, _pretty(sports))
        return {str(entry.get("key")) for entry in sports if isinstance(entry, dict)}

    def _odds_path(self, code: str) -> Path:
        filename = f"TheOddsAPI_{self._today():%Y%m%d}.json"
        return self._resource_root / code / "data" / "odds" / filename

    def _get(self, path: str, params: dict[str, str]) -> tuple[bytes, list[Any]]:
        request_params = {**params, "apiKey": self._api_key or ""}
        try:
            with httpx.Client(
                base_url=ODDS_API_BASE_URL,
                transport=self._transport,
                timeout=ODDS_REQUEST_TIMEOUT_SECONDS,
            ) as client:
                response = client.get(path, params=request_params)
        except httpx.TransportError as error:
            raise OddsApiError(
                f"The Odds API request failed: {type(error).__name__}"
            ) from None
        if response.status_code != 200:
            raise OddsApiError(f"The Odds API returned HTTP {response.status_code}")
        return response.content, _parse_list(response.content, path)


def _pretty(parsed: list[Any]) -> bytes:
    return (json.dumps(parsed, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _parse_list(raw: bytes, source: str) -> list[Any]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        raise OddsApiError(f"{source} is not valid JSON") from None
    if not isinstance(parsed, list):
        raise OddsApiError(f"{source} is not a JSON list")
    return parsed


def _latest_update(node: Any) -> datetime | None:
    """Return the newest last_update at any depth, or None when there is none."""
    latest: datetime | None = None
    stack = [node]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            value = current.get("last_update")
            if isinstance(value, str):
                stamp = datetime.fromisoformat(value)
                latest = stamp if latest is None or stamp > latest else latest
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)
    return latest


def _write_atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
