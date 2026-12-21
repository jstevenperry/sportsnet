"""API tests for the odds download admin endpoint."""

from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from sportsnet.application.dependencies import ApplicationDependencies
from sportsnet.application.odds_download import OddsDownloadResult
from sportsnet.config import AppSettings
from sportsnet.domain.errors import ValidationError
from sportsnet.main import create_app
from sportsnet.sports.registry import SportRegistry
from sportsnet.status import Outcome


class StubOdds:
    def __init__(self) -> None:
        self.sports: list[str] = []

    def download(self, sport: str) -> OddsDownloadResult:
        if sport == "BAD":
            raise ValidationError("invalid sport")
        self.sports.append(sport)
        return OddsDownloadResult(
            job_id="job-9",
            sport=sport,
            outcome=Outcome.COMPLETED,
            message="NO ODDS AVAILABLE",
        )


def _client(tmp_path: Path, odds: StubOdds) -> TestClient:
    dependencies = ApplicationDependencies(
        registry=SportRegistry(()),
        training=SimpleNamespace(),
        models=SimpleNamespace(),
        batch=SimpleNamespace(),
        tournaments=SimpleNamespace(),
        evaluation=SimpleNamespace(),
        odds=odds,
    )
    settings = AppSettings(_env_file=None, resource_root=tmp_path)
    return TestClient(create_app(settings, dependencies))


def test_odds_download_returns_result_for_sport(tmp_path: Path) -> None:
    odds = StubOdds()

    response = _client(tmp_path, odds).post("/admin/odds/downloads?sport=NBA")

    assert response.status_code == 200
    assert response.json() == {
        "jobId": "job-9",
        "sport": "NBA",
        "outcome": "COMPLETED",
        "message": "NO ODDS AVAILABLE",
    }
    assert odds.sports == ["NBA"]


def test_odds_download_rejects_invalid_sport(tmp_path: Path) -> None:
    response = _client(tmp_path, StubOdds()).post("/admin/odds/downloads?sport=BAD")

    assert response.status_code == 400
