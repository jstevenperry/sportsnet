"""NBA versioned feature and year schema."""

from sportsneurd.domain.schemas import SportSchema

COMMON_FEATURE_NAMES = (
    "nba_win_loss_percentage",
    "nba_simple_rating_system",
)
TEAM_FEATURE_NAMES = (
    "team_rank",
    "team_games",
    "team_minutes_played",
    "team_field_goals",
    "team_field_goal_attempts",
    "team_three_pointers",
    "team_three_point_attempts",
    "team_two_pointers",
    "team_two_point_attempts",
    "team_free_throws",
    "team_free_throw_attempts",
    "team_offensive_rebounds",
    "team_defensive_rebounds",
    "team_assists",
    "team_steals",
    "team_blocks",
    "team_turnovers",
    "team_personal_fouls",
    "team_points",
)
OPPONENT_FEATURE_NAMES = tuple(
    name.replace("team_", "opponent_", 1) for name in TEAM_FEATURE_NAMES
)
ADVANCED_FEATURE_NAMES = (
    "team_age",
    "team_wins",
    "team_losses",
    "team_pythagorean_wins",
    "team_pythagorean_losses",
    "team_margin_of_victory",
    "team_strength_of_schedule",
    "team_win_strength",
    "team_pythagorean_win_strength",
)
GAME_RATIO_FEATURE_NAMES = (
    "team_home_win_loss_ratio",
    "team_away_win_loss_ratio",
)
FEATURE_NAMES = (
    COMMON_FEATURE_NAMES
    + TEAM_FEATURE_NAMES
    + OPPONENT_FEATURE_NAMES
    + ADVANCED_FEATURE_NAMES
    + GAME_RATIO_FEATURE_NAMES
)

# Playoff victory counts map to labels 0-5.
# Simulation scores higher indexes as stronger.
NBA = SportSchema(
    sport_id="nba",
    display_name="National Basketball Association",
    feature_schema_version="nba-season-v2",
    feature_names=FEATURE_NAMES,
    output_classes=tuple(range(6)),
    season_years=tuple(range(2008, 2027)),
    training_years=tuple(range(2008, 2026)),
    smoothing_multiplicities=(1, 2, 4, 8, 14, 14),
)
