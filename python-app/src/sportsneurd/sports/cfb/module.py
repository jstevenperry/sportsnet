"""College football versioned feature and year schema."""

from sportsneurd.domain.schemas import SportSchema

OFFENSE_FEATURE_NAMES = (
    "offPts",
    "offPassCmp",
    "offPassAtt",
    "offPassPct",
    "offPassYds",
    "offPassTd",
    "offRushAtt",
    "offRushYds",
    "offRushAvg",
    "offRushTd",
    "offPlays",
    "offTotalYds",
    "offTotalAvg",
    "offFirstDownsPass",
    "offFirstDownsRush",
    "offFirstDownsPenalty",
    "offFirstDownsTotal",
    "offPenalties",
    "offPenaltyYds",
    "offFumbles",
    "offInterceptions",
    "offTurnovers",
)
DEFENSE_FEATURE_NAMES = (
    "defPts",
    "defPassCmp",
    "defPassAtt",
    "defPassPct",
    "defPassYds",
    "defPassTd",
    "defRushAtt",
    "defRushYds",
    "defRushAvg",
    "defRushTd",
    "defPlays",
    "defTotalYds",
    "defTotalAvg",
    "defFirstDownsPass",
    "defFirstDownsRush",
    "defFirstDownsPenalty",
    "defFirstDownsTotal",
    "defPenalties",
    "defPenaltyYds",
    "defFumbles",
    "defInterceptions",
    "defTurnovers",
)
SPECIAL_TEAMS_FEATURE_NAMES = (
    "stXpMade",
    "stXpAtt",
    "stXpPct",
    "stFgMade",
    "stFgAtt",
    "stFgPct",
    "stPts",
    "stPunts",
    "stPuntYds",
    "stPuntAvg",
    "stKickReturns",
    "stKickReturnYds",
    "stKickReturnAvg",
    "stKickReturnTd",
    "stPuntReturns",
    "stPuntReturnYds",
    "stPuntReturnAvg",
    "stPuntReturnTd",
)
FEATURE_NAMES = (
    OFFENSE_FEATURE_NAMES + DEFENSE_FEATURE_NAMES + SPECIAL_TEAMS_FEATURE_NAMES
)

# Playoff ranks map to labels 0-5. Simulation scores higher indexes as stronger.
CFB = SportSchema(
    sport_id="cfb",
    display_name="College Football",
    feature_schema_version="cfb-season-v1",
    feature_names=FEATURE_NAMES,
    output_classes=tuple(range(6)),
    season_years=tuple(range(2010, 2027)),
    training_years=tuple(range(2010, 2027)),
    smoothing_multiplicities=(1, 1, 1, 2, 2, 2),
)
