import { describe, expect, it } from "vitest";
import { parseRankingCsv } from "@/lib/ranking-table";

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
