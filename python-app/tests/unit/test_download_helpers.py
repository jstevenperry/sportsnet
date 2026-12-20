"""Unit tests for download job helpers and the balldontlie HTTP client."""

from pathlib import Path

import httpx
import pytest

from sportsnet.adapters.balldontlie import BalldontlieClient, RequestThrottle
from sportsnet.application.data_download import (
    DownloadJob,
    JobState,
    _provider_message,
    _write_atomic,
)


def test_to_dict_uses_camel_case_keys_and_current_counts() -> None:
    job = DownloadJob(job_id="job-9", sport="NFL", seasons=[2008], season_types=(3,))
    job.state = JobState.COMPLETED_WITH_ERRORS
    job.files_written = 4
    job.failed_requests = 2
    job.last_error = "HTTP 404 url=x message=y"
    job.elapsed_seconds = 12.5
    job.failed_teams = [{"teamId": 1, "abbreviation": "BUF", "error": "boom"}]
    job.progress_current = 3
    job.progress_total = 10

    assert job.to_dict() == {
        "jobId": "job-9",
        "state": "completed_with_errors",
        "sport": "NFL",
        "seasons": [2008],
        "seasonTypes": [3],
        "filesWritten": 4,
        "failedRequests": 2,
        "failedTeams": [{"teamId": 1, "abbreviation": "BUF", "error": "boom"}],
        "lastError": "HTTP 404 url=x message=y",
        "elapsedSeconds": 12.5,
        "progress": {"current": 3, "total": 10},
    }


def test_write_atomic_creates_parent_and_leaves_no_temporary(tmp_path: Path) -> None:
    target = tmp_path / "NFL" / "data" / "2008" / "games_BUF.json"

    _write_atomic(target, b'{"data": []}')

    assert target.read_bytes() == b'{"data": []}'
    assert list(target.parent.glob(".*.tmp")) == []


def test_write_atomic_replaces_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "teams.json"
    target.write_bytes(b"old")

    _write_atomic(target, b"new")

    assert target.read_bytes() == b"new"


def _response(**kwargs: object) -> httpx.Response:
    return httpx.Response(**kwargs)  # type: ignore[arg-type]


def test_provider_message_reads_message_key() -> None:
    response = _response(status_code=401, json={"message": "bad token"})

    assert _provider_message(response) == "bad token"


def test_provider_message_reads_error_key() -> None:
    response = _response(status_code=500, json={"error": "boom"})

    assert _provider_message(response) == "boom"


def test_provider_message_falls_back_to_text_for_non_json() -> None:
    response = _response(status_code=503, text="service down")

    assert _provider_message(response) == "service down"


def test_provider_message_falls_back_to_text_when_json_has_no_message() -> None:
    response = _response(status_code=400, text='{"detail": "other"}')

    assert _provider_message(response) == '{"detail": "other"}'


def test_provider_message_truncates_long_text() -> None:
    response = _response(status_code=503, text="x" * 500)

    assert len(_provider_message(response)) == 200


class _NoWait:
    def __init__(self) -> None:
        self.calls = 0

    def time(self) -> float:
        return 0.0

    def sleep(self, seconds: float) -> None:
        self.calls += 1


def test_client_sends_raw_token_in_authorization_header() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"data": []})

    clock = _NoWait()
    client = BalldontlieClient(
        api_token="secret-token",
        throttle=RequestThrottle(15.0, clock=clock.time, sleep=clock.sleep),
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    )

    response = client.get("/nfl/v1/teams")
    client.close()

    assert response.status_code == 200
    assert seen[0].headers["Authorization"] == "secret-token"
    assert "Bearer" not in seen[0].headers["Authorization"]


def test_client_waits_on_throttle_before_each_request() -> None:
    clock = _NoWait()
    client = BalldontlieClient(
        api_token="t",
        throttle=RequestThrottle(15.0, clock=clock.time, sleep=clock.sleep),
        base_url="https://example.test",
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"data": []})
        ),
    )

    client.get("/nfl/v1/teams")
    client.get("/nfl/v1/teams")
    client.close()

    assert clock.calls == 1


@pytest.mark.parametrize("path", ["/nfl/v1/teams", "/nfl/v1/games"])
def test_client_passes_query_parameters(path: str) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={})

    clock = _NoWait()
    client = BalldontlieClient(
        api_token="t",
        throttle=RequestThrottle(15.0, clock=clock.time, sleep=clock.sleep),
        base_url="https://example.test",
        transport=httpx.MockTransport(handler),
    )

    client.get(path, (("seasons[]", "2008"),))
    client.close()

    assert seen[0].url.params.get_list("seasons[]") == ["2008"]
