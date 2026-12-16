import { describe, expect, it } from "vitest";
import { parseRankingCsv, rankingCsv, rankingFileName } from "@/lib/ranking-table";

describe("rankingFileName", () => {
  it("includes sport, year, and a local timestamp", () => {
    const now = new Date(2026, 11, 5, 9, 4, 7);
    expect(rankingFileName("NBA", 2026, now)).toBe("nba-simulation-2026-20261205-090407.csv");
  });

  it("omits the year when it is not available", () => {
    const now = new Date(2026, 11, 5, 9, 4, 7);
    expect(rankingFileName("NBA", undefined, now)).toBe("nba-simulation-20261205-090407.csv");
  });
});

describe("rankingCsv", () => {
  it("writes the header and rows, quoting cells that need it", () => {
    const csv = rankingCsv({
      summary: null,
      rows: [{ rank: 1, team: 'Team, "A"', score: "10", averageScore: "1.5" }],
    });
    expect(csv).toBe(
      'Rank,Team Name,Tournament Score,Average Tournament Score\n1,"Team, ""A""",10,1.5\n',
    );
  });
});

describe("parseRankingCsv", () => {
  it("parses ranking rows", () => {
    const text =
      "Rank,Team Name,Tournament Score,Average Tournament Score\n1,Duke,0.9123,0.4562\n2,\"Saint, Mary's\",0.5000,0.2500\n";
    expect(parseRankingCsv(text)).toEqual({
      summary: null,
      rows: [
        { rank: 1, team: "Duke", score: "0.9123", averageScore: "0.4562" },
        { rank: 2, team: "Saint, Mary's", score: "0.5000", averageScore: "0.2500" },
      ],
    });
  });

  it("keeps summary lines that precede the header", () => {
    const text =
      "Simulation completed for nfl 2026.\nRank,Team Name,Tournament Score,Average Tournament Score\n1,Duke,0.9,0.3\n";
    expect(parseRankingCsv(text)).toEqual({
      summary: "Simulation completed for nfl 2026.",
      rows: [{ rank: 1, team: "Duke", score: "0.9", averageScore: "0.3" }],
    });
  });

  it("returns null for text that is not a ranking", () => {
    expect(parseRankingCsv("bracket text\nmore text")).toBeNull();
    expect(parseRankingCsv("Rank,Team Name,Tournament Score,Average Tournament Score\n")).toEqual({
      summary: null,
      rows: [],
    });
  });
});
