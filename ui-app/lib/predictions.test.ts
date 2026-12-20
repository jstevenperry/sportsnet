import { describe, expect, it } from "vitest";
import {
  actualWinner,
  buildResultsHtml,
  isCurbStomp,
  isNailBiter,
  predict,
  predictionsFileName,
  recentPickTone,
  recentResult,
  upcomingPickTone,
  type PredictionSchedule,
  type ScheduleGame,
} from "@/lib/predictions";

const scores = new Map([
  ["Boston Celtics", "101.2345"],
  ["Miami Heat", "99.8760"],
  ["Chicago Bulls", "101.2345"],
]);

function game(overrides: Partial<ScheduleGame> = {}): ScheduleGame {
  return {
    id: 1,
    date: "2026-10-21",
    homeTeam: "Boston Celtics",
    awayTeam: "Miami Heat",
    homeScore: 110,
    awayScore: 100,
    invalid: false,
    ...overrides,
  };
}

describe("predict", () => {
  it("picks the team with the higher tournament score", () => {
    const result = predict(game(), scores);

    expect(result.winner).toBe("Boston Celtics");
    expect(result.homeScore).toBe("101.2345");
    expect(result.awayScore).toBe("99.8760");
  });

  it("marks equal tournament scores as a tie", () => {
    const result = predict(game({ homeTeam: "Boston Celtics", awayTeam: "Chicago Bulls" }), scores);

    expect(result.winner).toBe("TIE");
  });

  it("returns no winner when a team is missing from the ranking", () => {
    const result = predict(game({ awayTeam: "Unknown Team" }), scores);

    expect(result.winner).toBeNull();
    expect(result.awayScore).toBeNull();
  });
});

describe("actualWinner", () => {
  it("returns the team with the higher final score", () => {
    expect(actualWinner(game({ homeScore: 90, awayScore: 95 }))).toBe("Miami Heat");
  });

  it("returns TIE for equal final scores", () => {
    expect(actualWinner(game({ homeScore: 95, awayScore: 95 }))).toBe("TIE");
  });

  it("returns null when the game has no final score", () => {
    expect(actualWinner(game({ homeScore: null, awayScore: null }))).toBeNull();
  });
});

describe("recentResult", () => {
  it("reports a correct prediction", () => {
    const result = recentResult(game({ homeScore: 110, awayScore: 100 }), scores);

    expect(result.label).toBe("Correct");
  });

  it("reports an incorrect prediction", () => {
    const result = recentResult(game({ homeScore: 90, awayScore: 100 }), scores);

    expect(result.label).toBe("Incorrect");
  });

  it("reports a tie prediction that matched a tied final score", () => {
    const result = recentResult(
      game({ homeTeam: "Boston Celtics", awayTeam: "Chicago Bulls", homeScore: 90, awayScore: 90 }),
      scores,
    );

    expect(result.label).toBe("Correct");
  });

  it("reports invalid games without scoring them", () => {
    const result = recentResult(game({ invalid: true }), scores);

    expect(result.label).toBe("Invalid");
  });
});

describe("recentPickTone", () => {
  it("is correct when the predicted winner matched the final score", () => {
    expect(recentPickTone(game(), scores)).toBe("correct");
  });

  it("is incorrect when the predicted winner lost", () => {
    expect(recentPickTone(game({ homeScore: 90, awayScore: 100 }), scores)).toBe("incorrect");
  });

  it("is still colored for invalid games", () => {
    expect(recentPickTone(game({ invalid: true }), scores)).toBe("correct");
  });

  it("is none when there is no prediction", () => {
    expect(recentPickTone(game({ homeTeam: "Unknown" }), scores)).toBe("none");
  });
});

describe("upcomingPickTone", () => {
  it("is visitor when the visiting team is predicted to win", () => {
    const visitorFavored = new Map([
      ["Boston Celtics", "99.0000"],
      ["Miami Heat", "101.0000"],
    ]);
    expect(upcomingPickTone(game({ homeScore: null, awayScore: null }), visitorFavored)).toBe("visitor");
  });

  it("has no color when the home team is predicted to win", () => {
    expect(upcomingPickTone(game({ homeScore: null, awayScore: null }), scores)).toBe("none");
  });

  it("is none for a predicted tie", () => {
    const tied = new Map([
      ["Boston Celtics", "101.2345"],
      ["Miami Heat", "101.2345"],
    ]);
    expect(upcomingPickTone(game({ homeScore: null, awayScore: null }), tied)).toBe("none");
  });
});

describe("buildResultsHtml", () => {
  const schedule: PredictionSchedule = {
    tournamentYear: 2026,
    today: "2026-10-28",
    lookbackDays: 7,
    windowStart: "2026-10-21",
    dataDate: "2026-10-20",
    bdlDataDate: "2026-10-21",
    recent: [game({ id: 1 })],
    upcoming: [game({ id: 2, date: "2026-10-30", homeScore: null, awayScore: null })],
  };

  it("writes WordPress block comments in matched pairs", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    const opened = html.match(/<!-- wp:/g) ?? [];
    const closed = html.match(/<!-- \/wp:/g) ?? [];
    expect(opened.length).toBeGreaterThan(0);
    expect(closed.length).toBe(opened.length);
  });

  it("includes both recent results and upcoming predictions", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    expect(html).toContain("Recent Results");
    expect(html).toContain("Upcoming Predictions");
    expect(html).toContain("Boston Celtics");
  });

  it("reports the CSV and BDL data dates as MM/DD/YYYY", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    expect(html).toContain("CSV data date: 10/20/2026");
    expect(html).toContain("BDL data date: 10/21/2026");
  });

  it("left-aligns column headers", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    expect(html).toContain('<th style="text-align:left');
    expect(html).not.toContain("<th>");
  });

  it("colors predicted winners with the same tones as the results table", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    expect(html).toMatch(/background-color:#(bbf7d0|fecaca)/);
  });

  it("tints the whole recent row for an incorrect prediction", () => {
    const incorrect = game({ id: 3, homeScore: 90, awayScore: 100 });
    const html = buildResultsHtml({ sport: "NBA", schedule: { ...schedule, recent: [incorrect], upcoming: [] }, scores });

    const red = html.match(/<td style="background-color:#fecaca;color:#7f1d1d;/g) ?? [];
    expect(red).toHaveLength(3);
  });

  it("tints only the final score cell for a correct prediction", () => {
    const correct = game({ id: 4 });
    const html = buildResultsHtml({ sport: "NBA", schedule: { ...schedule, recent: [correct], upcoming: [] }, scores });

    const green = html.match(/<td style="background-color:#bbf7d0;color:#14532d;/g) ?? [];
    expect(green).toHaveLength(1);
    expect(html).not.toContain("#fecaca");
  });

  it("shows upcoming tournament scores inside the matchup, not in a separate column", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule, scores });

    expect(html).not.toContain("Tournament Scores");
    expect(html).toMatch(/Miami Heat \([^)]+\) at Boston Celtics \([^)]+\)/);
  });

  it("shows network scores in recent matchups and omits the predicted winner", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule: { ...schedule, upcoming: [] }, scores });

    const recentSection = html.split("Upcoming Predictions")[0];
    expect(recentSection).toMatch(/Miami Heat \([^)]+\) at Boston Celtics \([^)]+\)/);
    expect(recentSection).not.toContain("Predicted Winner");
  });

  it("omits the result column from recent results", () => {
    const html = buildResultsHtml({ sport: "NBA", schedule: { ...schedule, upcoming: [] }, scores });

    expect(html).not.toContain(">Result<");
  });

  it("includes the generation date and time", () => {
    const generatedAt = new Date("2026-12-20T17:04:00Z");
    const html = buildResultsHtml({ sport: "NBA", schedule, scores, generatedAt });

    expect(html).toContain(`Generated: ${generatedAt.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}`);
  });

  it("escapes team names", () => {
    const html = buildResultsHtml({
      sport: "NBA",
      schedule: { ...schedule, recent: [], upcoming: [game({ homeTeam: "<b>X</b>" })] },
      scores,
    });

    expect(html).not.toContain("<b>X</b>");
    expect(html).toContain("&lt;b&gt;X&lt;/b&gt;");
  });
});

describe("isNailBiter", () => {
  const prediction = (homeScore: string | null, awayScore: string | null) => ({ homeScore, awayScore, winner: null });

  it("flags a predicted winner less than the chosen percent above the loser, whichever side wins", () => {
    expect(isNailBiter(prediction("105", "100"), 10)).toBe(true);
    expect(isNailBiter(prediction("100", "109.9"), 10)).toBe(true);
    expect(isNailBiter(prediction("140", "100"), 50)).toBe(true);
  });

  it("does not flag a winner at or beyond the chosen percent above the loser", () => {
    expect(isNailBiter(prediction("110", "100"), 10)).toBe(false);
    expect(isNailBiter(prediction("100", "150"), 10)).toBe(false);
    expect(isNailBiter(prediction("160", "100"), 50)).toBe(false);
  });

  it("does not flag a missing or non-positive network score", () => {
    expect(isNailBiter(prediction(null, "5"), 100)).toBe(false);
    expect(isNailBiter(prediction("100", "0"), 100)).toBe(false);
  });
});

describe("predictionsFileName", () => {
  it("includes the sport, season, and local date and time", () => {
    const now = new Date(2026, 11, 20, 12, 42, 5);
    expect(predictionsFileName("NBA", 2026, now)).toBe("nba-predictions-2026-20261220-124205.html");
  });
});

describe("isCurbStomp", () => {
  const prediction = (homeScore: string | null, awayScore: string | null) => ({ homeScore, awayScore, winner: null });

  it("flags a predicted score gap greater than the chosen factor", () => {
    expect(isCurbStomp(prediction("100", "9.9"), 10)).toBe(true);
    expect(isCurbStomp(prediction("1000", "9"), 100)).toBe(true);
  });

  it("does not flag a gap of exactly the chosen factor", () => {
    expect(isCurbStomp(prediction("100", "10"), 10)).toBe(false);
    expect(isCurbStomp(prediction("1000", "10"), 100)).toBe(false);
  });

  it("does not flag a missing or non-positive network score", () => {
    expect(isCurbStomp(prediction(null, "5"), 10)).toBe(false);
    expect(isCurbStomp(prediction("100", "0"), 10)).toBe(false);
  });
});
