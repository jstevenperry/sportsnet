"""Unit tests for the balldontlie season download job."""

import json
import logging
import threading
import time
import uuid
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import httpx
import pytest

from sportsnet.adapters.balldontlie import RequestThrottle
from sportsnet.application.data_download import (
    ActiveDownloadJobError,
    DownloadService,
    MissingApiTokenError,
    _teams_differences,
    format_elapsed,
)
from sportsnet.domain.errors import NotFoundError, SportsnetError

TOKEN = "test-token-value"
TODAY = date(2024, 1, 15)


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []
        self._lock = threading.Lock()

    def time(self) -> float:
        with self._lock:
            return self.now

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self.now += seconds


class Recorder:
    def __init__(self) -> None:
        self.requests: list[tuple[float, httpx.Request]] = []

    def record(self, clock: FakeClock, request: httpx.Request) -> None:
        self.requests.append((clock.time(), request))

    def paths(self) -> list[str]:
        return [request.url.path for _, request in self.requests]


def team(team_id: int, abbreviation: str) -> dict[str, Any]:
    return {
        "id": team_id,
        "conference": "East",
        "division": "North",
        "location": "Testville",
        "name": "Team",
        "full_name": f"Testville Team {abbreviation}",
        "abbreviation": abbreviation,
    }


def game(
    *,
    game_id: int,
    season: int,
    postseason: bool,
    home: dict[str, Any],
    visitor: dict[str, Any],
) -> dict[str, Any]:
    return {
        "id": game_id,
        "updated_at": "2024-01-01T00:00:00Z",
        "visitor_team": visitor,
        "home_team": home,
        "summary": None,
        "venue": None,
        "week": None,
        "date": "2008-09-07T17:00:00.000Z",
        "season": season,
        "postseason": postseason,
        "status": "STATUS_FINAL",
        "status_state": "post",
        "home_team_score": 20,
        "visitor_team_score": 17,
        "q1": None,
        "q2": None,
        "q3": None,
        "q4": None,
        "ot": None,
        "home_team_q1": None,
        "home_team_q2": None,
        "home_team_q3": None,
        "home_team_q4": None,
        "home_team_ot": None,
        "visitor_team_q1": None,
        "visitor_team_q2": None,
        "visitor_team_q3": None,
        "visitor_team_q4": None,
        "visitor_team_ot": None,
    }


def teams_body(abbreviations: list[str]) -> dict[str, Any]:
    return {"data": [team(index + 1, abr) for index, abr in enumerate(abbreviations)]}


def games_body(
    *,
    season: int,
    postseason: bool,
    team_abbr: str,
    team_id: int,
) -> dict[str, Any]:
    home = team(team_id, team_abbr)
    visitor = team(team_id + 100, "OPP")
    return {
        "data": [
            game(
                game_id=team_id * 10,
                season=season,
                postseason=postseason,
                home=home,
                visitor=visitor,
            )
        ],
        "meta": {"next_cursor": None, "per_page": 100},
    }


def make_service(
    tmp_path: Path,
    handler: Callable[[httpx.Request], httpx.Response],
    clock: FakeClock,
    *,
    token: str | None = TOKEN,
) -> DownloadService:
    throttle = RequestThrottle(15.0, clock=clock.time, sleep=clock.sleep)
    return DownloadService(
        resource_root=tmp_path,
        api_token=token,
        throttle=throttle,
        transport=httpx.MockTransport(handler),
        today=lambda: TODAY,
        clock=clock.time,
    )


def wait_for_job(service: DownloadService, job_id: str) -> dict[str, object]:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        snapshot = service.get(job_id).to_dict()
        if snapshot["state"] != "running":
            return snapshot
        time.sleep(0.01)
    raise AssertionError("job did not finish")


def json_response(body: Any, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json=body)


def router(
    teams: Callable[[], httpx.Response],
    games: Callable[[httpx.Request], httpx.Response],
    recorder: Recorder,
    clock: FakeClock,
) -> Callable[[httpx.Request], httpx.Response]:
    def handle(request: httpx.Request) -> httpx.Response:
        recorder.record(clock, request)
        if request.url.path.endswith("/teams"):
            return teams()
        return games(request)

    return handle


def team_id_of(request: httpx.Request) -> int:
    return int(request.url.params.get_list("team_ids[]")[0])


def test_writes_teams_and_games_files(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        team_id = team_id_of(request)
        abbr = {1: "BUF", 2: "MIA"}[team_id]
        return json_response(
            games_body(season=2008, postseason=False, team_abbr=abbr, team_id=team_id)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert snapshot["failedRequests"] == 0
    assert snapshot["lastError"] is None
    teams_file = tmp_path / "NFL" / "data" / "teams.json"
    assert json.loads(teams_file.read_text())["data"][0]["abbreviation"] == "BUF"
    assert (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").is_file()
    assert (tmp_path / "NFL" / "data" / "2008" / "games_MIA.json").is_file()


def test_sends_token_and_bracketed_params(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    wait_for_job(service, job.job_id)

    assert recorder.paths() == ["/nfl/v1/teams", "/nfl/v1/games"]
    _, games_request = recorder.requests[1]
    assert games_request.headers["Authorization"] == TOKEN
    assert games_request.url.params.get_list("seasons[]") == ["2008"]
    assert games_request.url.params.get_list("team_ids[]") == ["1"]
    assert games_request.url.params.get_list("season_types[]") == ["2"]


def test_throttles_every_request_including_teams(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA"])),
        lambda request: json_response(
            games_body(
                season=2008,
                postseason=False,
                team_abbr={1: "BUF", 2: "MIA"}[team_id_of(request)],
                team_id=team_id_of(request),
            )
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    wait_for_job(service, job.job_id)

    times = [when for when, _ in recorder.requests]
    assert len(times) == 3
    for earlier, later in zip(times, times[1:], strict=False):
        assert later - earlier >= 15.0


def test_listed_status_on_games_stops_entire_run(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        return json_response({"error": "Too many requests"}, status=429)

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA", "NYJ"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams", "/nfl/v1/games"]
    assert "429" in str(snapshot["lastError"])
    assert "/nfl/v1/games" in str(snapshot["lastError"])
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").exists()
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_MIA.json").exists()


def test_listed_status_on_teams_stops_before_any_games(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response({"error": "Unauthorized"}, status=401),
        lambda request: json_response(teams_body([])),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams"]
    assert "401" in str(snapshot["lastError"])


def test_transport_errors_retry_twice_then_continue(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        if team_id_of(request) == 1:
            raise httpx.ConnectError("connection refused", request=request)
        return json_response(
            games_body(season=2008, postseason=False, team_abbr="MIA", team_id=2)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert recorder.paths() == [
        "/nfl/v1/teams",
        "/nfl/v1/games",
        "/nfl/v1/games",
        "/nfl/v1/games",
        "/nfl/v1/games",
    ]
    assert snapshot["state"] == "completed_with_errors"
    assert snapshot["failedRequests"] == 1
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").exists()
    assert (tmp_path / "NFL" / "data" / "2008" / "games_MIA.json").is_file()


def test_failed_games_request_log_identifies_team_and_query(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        if team_id_of(request) == 1:
            raise httpx.ConnectError("connection refused", request=request)
        return json_response(
            games_body(season=2008, postseason=False, team_abbr="MIA", team_id=2)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)
    caplog.set_level(logging.INFO, logger="sportsnet.application.data_download")

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    failure_lines = [
        record.getMessage()
        for record in caplog.records
        if "failed" in record.getMessage() and "/nfl/v1/games" in record.getMessage()
    ]
    assert failure_lines
    for line in failure_lines:
        assert "team_id=1" in line
        assert "abbreviation=BUF" in line
        assert "seasons[]=2008" in line
        assert "season_types[]=2" in line
    assert "abbreviation=BUF" in snapshot["lastError"]


def test_unlisted_status_retries_then_succeeds(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    attempts = {"count": 0}

    def games(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] <= 2:
            return json_response({"error": "bad gateway"}, status=502)
        return json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert snapshot["failedRequests"] == 0
    assert (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").is_file()


def test_validation_failure_stops_job_and_writes_nothing_for_team(
    tmp_path: Path,
) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        team_id = team_id_of(request)
        if team_id == 1:
            return json_response(
                games_body(season=2007, postseason=False, team_abbr="BUF", team_id=1)
            )
        return json_response(
            games_body(season=2008, postseason=False, team_abbr="MIA", team_id=2)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams", "/nfl/v1/games"]
    assert "BUF" in str(snapshot["lastError"])
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").exists()
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_MIA.json").exists()


def nba_team(team_id: int, abbreviation: str) -> dict[str, Any]:
    return {
        "id": team_id,
        "conference": "East",
        "division": "Atlantic",
        "city": "Testville",
        "name": "Team",
        "full_name": f"Testville Team {abbreviation}",
        "abbreviation": abbreviation,
    }


def nba_game(
    *,
    game_id: int,
    season: int,
    postseason: bool,
    home: dict[str, Any],
    visitor: dict[str, Any],
) -> dict[str, Any]:
    quarters = {
        f"{side}_{name}": None
        for side in ("home", "visitor")
        for name in ("q1", "q2", "q3", "q4", "ot1", "ot2", "ot3")
    }
    return {
        "id": game_id,
        "date": "2008-10-29T00:00:00.000Z",
        "datetime": "2008-10-29T00:00:00.000Z",
        "season": season,
        "postseason": postseason,
        "status": "Final",
        "status_state": "post",
        "home_team": home,
        "visitor_team": visitor,
        "home_team_score": 100,
        "visitor_team_score": 90,
        **quarters,
    }


def nba_games_body(
    *,
    season: int,
    team_abbr: str,
    team_id: int,
    next_cursor: int | None = None,
) -> dict[str, Any]:
    home = nba_team(team_id, team_abbr)
    visitor = nba_team(team_id + 100, "OPP")
    return {
        "data": [
            nba_game(
                game_id=team_id * 10,
                season=season,
                postseason=False,
                home=home,
                visitor=visitor,
            )
        ],
        "meta": {"next_cursor": next_cursor, "per_page": 100},
    }


def test_nba_keeps_active_teams_and_requests_full_season(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    teams = {
        "data": [
            nba_team(1, "ATL"),
            nba_team(2, "BOS"),
            nba_team(30, "WAS"),
            nba_team(42, "WAS"),
            nba_team(50, "DN"),
            nba_team(2852, "MTA"),
            nba_team(4533, "MTA"),
        ]
    }

    def games(request: httpx.Request) -> httpx.Response:
        team_id = team_id_of(request)
        abbr = {1: "ATL", 2: "BOS", 30: "WAS"}[team_id]
        return json_response(
            nba_games_body(season=2008, team_abbr=abbr, team_id=team_id)
        )

    handler = router(lambda: json_response(teams), games, recorder, clock)
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert recorder.paths() == [
        "/nba/v1/teams",
        "/nba/v1/games",
        "/nba/v1/games",
        "/nba/v1/games",
    ]
    teams_file = tmp_path / "NBA" / "data" / "teams.json"
    kept = json.loads(teams_file.read_text())["data"]
    assert [entry["id"] for entry in kept] == [1, 2, 30]
    _, games_request = recorder.requests[1]
    assert games_request.url.params.get_list("per_page") == ["100"]
    assert games_request.url.params.get_list("season_types[]") == ["regular"]

    assert (tmp_path / "NBA" / "data" / "2008" / "games_BOS.json").is_file()
    assert (tmp_path / "NBA" / "data" / "2008" / "games_WAS.json").is_file()


def test_nba_follows_next_cursor_and_writes_all_pages(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("cursor") == "25":
            second = nba_games_body(season=2008, team_abbr="ATL", team_id=1)
            second["data"][0]["id"] = 999
            return json_response(second)
        return json_response(
            nba_games_body(season=2008, team_abbr="ATL", team_id=1, next_cursor=25)
        )

    handler = router(
        lambda: json_response({"data": [nba_team(1, "ATL")]}),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    games_requests = [
        req for _, req in recorder.requests if req.url.path == "/nba/v1/games"
    ]
    assert len(games_requests) == 2
    assert games_requests[0].url.params.get_list("cursor") == []
    assert games_requests[1].url.params.get_list("cursor") == ["25"]
    assert games_requests[1].url.params.get_list("per_page") == ["100"]
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2008" / "games_ATL.json").read_text()
    )
    assert [game["id"] for game in written["data"]] == [10, 999]
    assert written["meta"]["next_cursor"] is None


def test_nba_logs_each_follow_up_page_with_cursor(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("cursor") == "25":
            return json_response(
                nba_games_body(season=2008, team_abbr="ATL", team_id=1)
            )
        return json_response(
            nba_games_body(season=2008, team_abbr="ATL", team_id=1, next_cursor=25)
        )

    handler = router(
        lambda: json_response({"data": [nba_team(1, "ATL")]}),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)
    caplog.set_level(logging.INFO, logger="sportsnet.application.data_download")

    job = service.start("nba", 2008)
    wait_for_job(service, job.job_id)

    assert "fetching page season=2008 abbreviation=ATL cursor=25" in caplog.text
    assert "cursor=None" not in caplog.text


def test_nba_repeated_next_cursor_fails_without_writing_file(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response({"data": [nba_team(1, "ATL")]}),
        lambda request: json_response(
            nba_games_body(season=2008, team_abbr="ATL", team_id=1, next_cursor=25)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert "ATL" in str(snapshot["lastError"])
    assert not (tmp_path / "NBA" / "data" / "2008" / "games_ATL.json").exists()


def test_nba_keeps_postseason_flagged_game_in_regular_season(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    home = nba_team(1, "CHA")
    visitor = nba_team(101, "OPP")
    flagged = nba_game(
        game_id=900, season=2000, postseason=True, home=home, visitor=visitor
    )
    regular = nba_game(
        game_id=901, season=2000, postseason=False, home=home, visitor=visitor
    )
    body = {"data": [flagged, regular], "meta": {"next_cursor": None, "per_page": 100}}
    handler = router(
        lambda: json_response({"data": [nba_team(1, "CHA")]}),
        lambda request: json_response(body),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2000)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2000" / "games_CHA.json").read_text()
    )
    assert [game["id"] for game in written["data"]] == [900, 901]


def test_nba_sends_season_type_name_and_keeps_all_games(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    home = nba_team(1, "CHA")
    visitor = nba_team(101, "OPP")
    body = {
        "data": [
            nba_game(
                game_id=900, season=2008, postseason=True, home=home, visitor=visitor
            ),
            nba_game(
                game_id=901, season=2008, postseason=False, home=home, visitor=visitor
            ),
        ],
        "meta": {"next_cursor": None, "per_page": 100},
    }
    handler = router(
        lambda: json_response({"data": [nba_team(1, "CHA")]}),
        lambda request: json_response(body),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008, "playoffs")
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    _, games_request = recorder.requests[1]
    assert games_request.url.params.get_list("season_types[]") == ["playoffs"]
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2008" / "games_CHA.json").read_text()
    )
    assert [game["id"] for game in written["data"]] == [900, 901]


def test_nba_multiple_season_types_merge_into_one_games_file(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    home = nba_team(1, "CHA")
    visitor = nba_team(101, "OPP")
    body = {
        "data": [
            nba_game(
                game_id=900, season=2008, postseason=True, home=home, visitor=visitor
            ),
            nba_game(
                game_id=901, season=2008, postseason=False, home=home, visitor=visitor
            ),
        ],
        "meta": {"next_cursor": None, "per_page": 100},
    }
    handler = router(
        lambda: json_response({"data": [nba_team(1, "CHA")]}),
        lambda request: json_response(body),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008, "regular,playoffs")
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert snapshot["seasonTypes"] == ["regular", "playoffs"]
    requested = [
        request.url.params.get_list("season_types[]")
        for _, request in recorder.requests[1:]
    ]
    assert requested == [["regular"], ["playoffs"]]
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2008" / "games_CHA.json").read_text()
    )
    assert sorted(game["id"] for game in written["data"]) == [900, 901]


@pytest.mark.parametrize("season_type", ["regular,2", "regular,regular", "regular,"])
def test_nba_rejects_invalid_season_type_list(tmp_path: Path, season_type: str) -> None:
    clock = FakeClock()
    service = make_service(
        tmp_path,
        router(
            lambda: json_response({}), lambda r: json_response({}), Recorder(), clock
        ),
        clock,
    )

    with pytest.raises(SportsnetError):
        service.start("nba", 2008, season_type)


def test_nba_keeps_game_returned_in_multiple_passes_once(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    home = nba_team(1, "CHA")
    visitor = nba_team(101, "OPP")
    body = {
        "data": [
            nba_game(
                game_id=900, season=2008, postseason=True, home=home, visitor=visitor
            ),
        ],
        "meta": {"next_cursor": None, "per_page": 100},
    }
    handler = router(
        lambda: json_response({"data": [nba_team(1, "CHA")]}),
        lambda request: json_response(body),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008, "regular,playoffs")
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2008" / "games_CHA.json").read_text()
    )
    assert [game["id"] for game in written["data"]] == [900]


def test_nba_playin_pass_keeps_non_postseason_game(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    home = nba_team(1, "CHA")
    visitor = nba_team(101, "OPP")
    body = {
        "data": [
            nba_game(
                game_id=950, season=2008, postseason=False, home=home, visitor=visitor
            ),
            nba_game(
                game_id=951, season=2008, postseason=True, home=home, visitor=visitor
            ),
        ],
        "meta": {"next_cursor": None, "per_page": 100},
    }
    handler = router(
        lambda: json_response({"data": [nba_team(1, "CHA")]}),
        lambda request: json_response(body),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008, "playin")
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    written = json.loads(
        (tmp_path / "NBA" / "data" / "2008" / "games_CHA.json").read_text()
    )
    assert [game["id"] for game in written["data"]] == [950, 951]


def test_nba_rejects_integer_season_type(tmp_path: Path) -> None:
    clock = FakeClock()
    service = make_service(
        tmp_path,
        router(
            lambda: json_response({}), lambda r: json_response({}), Recorder(), clock
        ),
        clock,
    )

    with pytest.raises(SportsnetError):
        service.start("nba", 2008, 2)


def test_nfl_rejects_season_type_name(tmp_path: Path) -> None:
    clock = FakeClock()
    service = make_service(
        tmp_path,
        router(
            lambda: json_response({}), lambda r: json_response({}), Recorder(), clock
        ),
        clock,
    )

    with pytest.raises(SportsnetError):
        service.start("nfl", 2008, "regular")


def test_nba_team_requires_city_not_location(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    located = nba_team(1, "ATL")
    del located["city"]
    located["location"] = "Testville"
    handler = router(
        lambda: json_response({"data": [located]}),
        lambda request: json_response(
            nba_games_body(season=2008, team_abbr="ATL", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert not (tmp_path / "NBA" / "data" / "teams.json").exists()


def test_nba_game_without_nfl_only_fields_is_accepted(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response({"data": [nba_team(1, "ATL")]}),
        lambda request: json_response(
            nba_games_body(season=2008, team_abbr="ATL", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nba", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert (tmp_path / "NBA" / "data" / "2008" / "games_ATL.json").is_file()


def test_game_must_include_requested_team(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="XXX", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").exists()


@pytest.mark.parametrize(
    ("season_type", "postseason"),
    [(2, False), (3, True)],
)
def test_postseason_flag_matches_season_type(
    tmp_path: Path, season_type: int, postseason: bool
) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(
                season=2008,
                postseason=postseason,
                team_abbr="BUF",
                team_id=1,
            )
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008, season_type)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"


def test_teams_file_is_renamed_only_after_validation(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    data_dir = tmp_path / "NFL" / "data"
    data_dir.mkdir(parents=True)
    existing = data_dir / "teams.json"
    existing.write_text('{"data": [], "old": true}')

    invalid_teams = {"data": [{"id": 1, "abbreviation": "BUF"}]}
    handler = router(
        lambda: json_response(invalid_teams),
        lambda request: json_response({}),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert existing.read_text() == '{"data": [], "old": true}'
    assert not (data_dir / "teams.json.20240115").exists()


def test_identical_teams_response_does_not_archive_existing_file(
    tmp_path: Path,
) -> None:
    clock = FakeClock()
    recorder = Recorder()
    data_dir = tmp_path / "NFL" / "data"
    data_dir.mkdir(parents=True)
    old_text = json.dumps(teams_body(["BUF"]))
    (data_dir / "teams.json").write_text(old_text)
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    assert not (data_dir / "teams.json.20240115").exists()
    assert (data_dir / "teams.json").read_text() == old_text


def test_differing_teams_response_stops_run_before_any_games(
    tmp_path: Path,
) -> None:
    clock = FakeClock()
    recorder = Recorder()
    data_dir = tmp_path / "NFL" / "data"
    data_dir.mkdir(parents=True)
    existing = data_dir / "teams.json"
    old_text = json.dumps(teams_body(["BUF"]))
    existing.write_text(old_text)
    handler = router(
        lambda: json_response(teams_body(["BUF", "NYJ"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams"]
    last_error = str(snapshot["lastError"])
    assert "teams data differs from existing" in last_error
    assert "team 2 only in current response" in last_error
    assert existing.read_text() == old_text
    archived = data_dir / "teams.json.20240115"
    assert archived.read_text() == old_text


def test_teams_difference_reports_changed_fields() -> None:
    old = json.dumps(teams_body(["BUF", "NYJ"])).encode()
    changed = teams_body(["BUF", "NYJ"])
    changed["data"][1]["abbreviation"] = "NYX"
    differences = _teams_differences(old, json.dumps(changed).encode())

    assert differences == [
        "team 2 abbreviation: 'NYJ' -> 'NYX'",
    ]


def test_teams_difference_ignores_meta_changes() -> None:
    old = json.dumps(teams_body(["BUF", "NYJ"])).encode()
    changed = teams_body(["BUF", "NYJ"])
    changed["meta"] = {"per_page": 100, "next_cursor": 2}

    assert _teams_differences(old, json.dumps(changed).encode()) == []


def test_unparseable_archived_teams_file_stops_run(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    data_dir = tmp_path / "NFL" / "data"
    data_dir.mkdir(parents=True)
    existing = data_dir / "teams.json"
    existing.write_text("not json")
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams"]
    assert "not valid JSON" in str(snapshot["lastError"])
    assert existing.read_text() == "not json"


def test_second_job_is_rejected_while_first_runs(tmp_path: Path) -> None:
    clock = FakeClock()
    release = threading.Event()
    entered = threading.Event()

    def teams() -> httpx.Response:
        entered.set()
        release.wait(timeout=10)
        return json_response(teams_body(["BUF"]))

    handler = router(
        teams,
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        Recorder(),
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    first = service.start("nfl", 2008)
    assert entered.wait(timeout=10)
    with pytest.raises(ActiveDownloadJobError) as conflict:
        service.start("nfl", 2008)
    assert conflict.value.active_job_id == first.job_id

    release.set()
    wait_for_job(service, first.job_id)


def test_missing_token_is_rejected(tmp_path: Path) -> None:
    clock = FakeClock()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response({}),
        Recorder(),
        clock,
    )
    service = make_service(tmp_path, handler, clock, token=None)

    with pytest.raises(MissingApiTokenError):
        service.start("nfl", 2008)


def test_invalid_sport_is_rejected(tmp_path: Path) -> None:
    clock = FakeClock()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response({}),
        Recorder(),
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    with pytest.raises(SportsnetError):
        service.start("nfl/../x", 2008)


def test_unknown_job_lookup_raises_not_found(tmp_path: Path) -> None:
    clock = FakeClock()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response({}),
        Recorder(),
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    with pytest.raises(NotFoundError):
        service.get("no-such-job")


@pytest.mark.parametrize(
    "teams_response",
    [
        lambda: json_response({"data": []}),
        lambda: json_response({"data": [team(1, "BUF"), team(1, "NYJ")]}),
        lambda: json_response({"data": [team(1, "BUF"), team(2, "BUF")]}),
        lambda: json_response({"data": [team(1, "B-UF")]}),
        lambda: json_response([]),
        lambda: httpx.Response(200, text="<html>not json</html>"),
        lambda: json_response({"data": [{"id": 1, "abbreviation": "BUF"}]}),
        lambda: json_response(
            {
                "data": [
                    {
                        "id": "1",
                        "abbreviation": "BUF",
                        "conference": "E",
                        "division": "N",
                        "location": "L",
                        "name": "N",
                        "full_name": "F",
                    }
                ]
            }
        ),
        lambda: json_response({"data": ["BUF"]}),
    ],
    ids=[
        "empty-data",
        "duplicate-id",
        "duplicate-abbreviation",
        "abbreviation-with-punctuation",
        "not-an-object",
        "not-json",
        "missing-team-fields",
        "id-as-string",
        "item-not-object",
    ],
)
def test_invalid_teams_response_stops_job_before_any_games(
    tmp_path: Path, teams_response: Callable[[], httpx.Response]
) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        teams_response,
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert snapshot["filesWritten"] == 0
    assert recorder.paths() == ["/nfl/v1/teams"]
    assert not (tmp_path / "NFL" / "data" / "teams.json").exists()


def test_games_response_that_is_not_json_stops_job(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF", "NYJ"])),
        lambda request: httpx.Response(200, text="garbage"),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths().count("/nfl/v1/games") == 1


def test_unexpected_exception_marks_job_failed(tmp_path: Path) -> None:
    clock = FakeClock()

    def teams() -> httpx.Response:
        raise RuntimeError("boom")

    handler = router(
        teams,
        lambda request: json_response({}),
        Recorder(),
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert snapshot["lastError"] == "unexpected error: RuntimeError"


def test_teams_transport_failure_stops_job_after_retries(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def teams() -> httpx.Response:
        raise httpx.ConnectError("refused")

    handler = router(
        teams,
        lambda request: json_response({}),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths() == ["/nfl/v1/teams"] * 3


@pytest.mark.parametrize(
    "games_response",
    [
        lambda: json_response({"meta": {}}),
        lambda: json_response({"data": []}),
        lambda: json_response({"data": ["not-a-game"], "meta": {}}),
    ],
    ids=["data-missing", "meta-missing", "game-not-object"],
)
def test_invalid_games_structure_stops_job(
    tmp_path: Path, games_response: Callable[[], httpx.Response]
) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF", "NYJ"])),
        lambda request: games_response(),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert snapshot["filesWritten"] == 1
    assert recorder.paths().count("/nfl/v1/games") == 1


def test_postseason_true_on_regular_season_request_stops_job(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF", "NYJ"])),
        lambda request: json_response(
            games_body(season=2008, postseason=True, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008, 2)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "failed"
    assert recorder.paths().count("/nfl/v1/games") == 1
    assert not (tmp_path / "NFL" / "data" / "2008" / "games_BUF.json").exists()


def test_job_id_is_canonical_uuid(tmp_path: Path) -> None:
    clock = FakeClock()
    service = make_service(
        tmp_path, lambda request: json_response({}, status=500), clock
    )

    job = service.start("nfl", 2008, 2)
    wait_for_job(service, job.job_id)

    assert str(uuid.UUID(job.job_id)) == job.job_id


def test_status_reports_elapsed_seconds_and_freezes_at_finish(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clock = FakeClock()

    def handler(request: httpx.Request) -> httpx.Response:
        clock.sleep(5.0)
        return json_response({}, status=500)

    service = make_service(tmp_path, handler, clock)
    caplog.set_level(logging.INFO, logger="sportsnet.application.data_download")

    job = service.start("nfl", 2008, 2)
    snapshot = wait_for_job(service, job.job_id)
    clock.sleep(100.0)
    later = service.get(job.job_id).to_dict()

    assert snapshot["elapsedSeconds"] == 5.0
    assert later["elapsedSeconds"] == 5.0
    assert "elapsed=00:00:05" in caplog.text


def test_format_elapsed_renders_hours_minutes_seconds() -> None:
    assert format_elapsed(0.0) == "00:00:00"
    assert format_elapsed(59.4) == "00:00:59"
    assert format_elapsed(3725.0) == "01:02:05"
    assert format_elapsed(90000.2) == "25:00:00"


def test_failed_teams_lists_each_team_needing_manual_download(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    clock = FakeClock()
    recorder = Recorder()

    def games(request: httpx.Request) -> httpx.Response:
        if team_id_of(request) in (1, 3):
            raise httpx.ConnectError("connection refused", request=request)
        return json_response(
            games_body(season=2008, postseason=False, team_abbr="MIA", team_id=2)
        )

    handler = router(
        lambda: json_response(teams_body(["BUF", "MIA", "NYJ"])),
        games,
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)
    caplog.set_level(logging.INFO, logger="sportsnet.application.data_download")

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert [entry["teamId"] for entry in snapshot["failedTeams"]] == [1, 3]
    assert [entry["abbreviation"] for entry in snapshot["failedTeams"]] == [
        "BUF",
        "NYJ",
    ]
    assert "ConnectError" in snapshot["failedTeams"][0]["error"]
    assert "failed_teams=2008:BUF,2008:NYJ" in caplog.text


def test_existing_games_file_is_archived_before_overwrite(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    season_dir = tmp_path / "NFL" / "data" / "2008"
    season_dir.mkdir(parents=True)
    (season_dir / "games_BUF.json").write_text('{"data": [], "old": true}')
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    snapshot = wait_for_job(service, job.job_id)

    assert snapshot["state"] == "succeeded"
    archived = season_dir / "archive" / "games_BUF.json.20240115"
    assert archived.read_text() == '{"data": [], "old": true}'
    current = json.loads((season_dir / "games_BUF.json").read_text())
    assert current["data"][0]["home_team"]["abbreviation"] == "BUF"


def test_games_file_without_existing_copy_is_not_archived(tmp_path: Path) -> None:
    clock = FakeClock()
    recorder = Recorder()
    handler = router(
        lambda: json_response(teams_body(["BUF"])),
        lambda request: json_response(
            games_body(season=2008, postseason=False, team_abbr="BUF", team_id=1)
        ),
        recorder,
        clock,
    )
    service = make_service(tmp_path, handler, clock)

    job = service.start("nfl", 2008)
    wait_for_job(service, job.job_id)

    assert not (tmp_path / "NFL" / "data" / "2008" / "archive").exists()
