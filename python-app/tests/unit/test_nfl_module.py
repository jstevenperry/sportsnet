import pytest

from sportsneurd.domain.datasets import assemble_dataset
from sportsneurd.domain.models import SeasonData, TournamentParticipant
from sportsneurd.sports.nfl.module import FEATURE_NAMES, NFL

EXPECTED_NAMES = (
    "pointsFor",
    "yards",
    "yardsPerPlay",
    "plays",
    "turnovers",
    "fumblesLost",
    "firstDowns",
    "completedPasses",
    "passAttempts",
    "ydPassing",
    "passingTd",
    "interceptions",
    "netYdPerPassAtt",
    "passing1d",
    "rushingAtt",
    "rushingYd",
    "rushingTd",
    "rushingYdPerAtt",
    "rushing1d",
    "penalties",
    "penaltyYd",
    "firstDownsByPenalty",
    "driveScorePct",
    "driveOffensiveToPct",
    "expectedPtsByAllOffense",
    "pointsAgainst",
    "yardsAgainst",
    "takeaways",
    "yardsPerPlayAgainst",
    "playsAgainst",
    "firstDownsAgainst",
    "completedPassesAgainst",
    "ydPassingAgainst",
    "passingTdAgainst",
    "picks",
    "netYdPerPassAttAgainst",
    "passing1dAgainst",
    "rushingYdAgainst",
    "rushingTdAgainst",
    "rushing1dAgainst",
    "penaltiesAgainst",
    "penaltyYdAgainst",
    "firstDownsByPenaltyAgainst",
    "driveScorePctAgainst",
    "driveOffensiveToPctAgainst",
    "expectedPtsByAllDefense",
    "homeWinLossRatio",
    "awayWinLossRatio",
)


def test_nfl_schema_contract() -> None:
    assert NFL.sport_id == "nfl"
    assert NFL.feature_schema_version == "nfl-season-v2"
    assert FEATURE_NAMES == NFL.feature_names == EXPECTED_NAMES
    assert NFL.input_width == 48
    assert NFL.output_classes == tuple(range(6))
    assert NFL.season_years == tuple(range(2009, 2024))
    assert NFL.training_years == tuple(range(2009, 2027))
    assert NFL.smoothing_multiplicities == (1, 1, 1, 2, 2, 2)


@pytest.mark.parametrize("smoothing", [False, True])
def test_nfl_smoothing_is_optional_and_preserves_input(smoothing: bool) -> None:
    season = {
        f"Team {label}": SeasonData(
            "nfl", 2022, f"Team {label}", (float(label),) * NFL.input_width
        )
        for label in range(6)
    }
    participants = tuple(
        TournamentParticipant(2022, name, i) for i, name in enumerate(season)
    )
    result = assemble_dataset(
        NFL, {2022: season}, participants, (2022,), smoothing=smoothing
    )
    assert result.labels == (
        (0, 1, 2, 3, 3, 4, 4, 5, 5) if smoothing else tuple(range(6))
    )
    assert len(season) == len(participants) == 6
