// @vitest-environment jsdom
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PredictionTables } from "@/components/PredictionTables";
import type { PredictionSchedule } from "@/lib/predictions";

const schedule: PredictionSchedule = {
  tournamentYear: 2026,
  today: "2026-10-28",
  lookbackDays: 7,
  windowStart: "2026-10-21",
  dataDate: "2026-10-20",
  bdlDataDate: "2026-10-21",
  oddsDataDate: "2026-10-28T11:30-04:00",
  recent: [],
  upcoming: [],
};

describe("PredictionTables", () => {
  it("shows the data dates above the collapsed recent games section", () => {
    const { container } = render(<PredictionTables schedule={schedule} scores={new Map()} />);

    const details = container.querySelector("details");
    expect(details).not.toBeNull();
    expect(details?.open).toBe(false);
    const csv = screen.getByText("CSV data date").closest("p") as Node;
    expect(csv.compareDocumentPosition(details as Node) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows the networks used, CSV data date, and BDL data date on one line", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} networksUsed={3} />);

    const line = screen.getByText("Number of networks used").closest("p");
    expect(line?.classList.contains("predictions-meta")).toBe(true);
    expect(line?.contains(screen.getByText("CSV data date"))).toBe(true);
    expect(line?.contains(screen.getByText("BDL data date"))).toBe(true);
    expect(line?.textContent).toContain("3");
  });

  it("shows the odds data date on the data-date line", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} />);

    const line = screen.getByText("CSV data date").closest("p");
    expect(line?.contains(screen.getByText("Odds data date"))).toBe(true);
    expect(line?.textContent).toContain("10/28/2026 11:30");
  });

  it("hides the odds data date when there are no odds", () => {
    render(<PredictionTables schedule={{ ...schedule, oddsDataDate: null }} scores={new Map()} />);

    expect(screen.queryByText("Odds data date")).toBeNull();
  });

  it("shows the elapsed time on the same line as the other run details", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} networksUsed={3} elapsedMillis={65_000} />);

    const line = screen.getByText("Elapsed time").closest("p");
    expect(line?.classList.contains("predictions-meta")).toBe(true);
    expect(line?.textContent).toContain("00:01:05");
  });

  it("collapses the Upcoming games section by default", () => {
    const { container } = render(<PredictionTables schedule={schedule} scores={new Map()} />);

    const details = container.querySelectorAll("details")[1];
    expect(details?.open).toBe(false);
    expect(details?.querySelector("summary")?.textContent).toBe("Upcoming games");
  });

  it("shows the ROAD WIN and UPSET pills above the Predicted Winner column", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} />);

    expect(screen.getByText("ROAD WIN").closest("th")?.textContent).toContain("UPSET");
    expect(screen.queryByRole("combobox")).toBeNull();
  });
  it("shows the AWAY AT HOME legend in the Matchup column header", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    const legend = screen.getByText("AWAY (H2H,NETWORK SCORE) AT HOME (H2H,NETWORK SCORE)");
    expect(legend.closest("th")?.textContent).toContain("Matchup");
    expect(screen.getByRole("columnheader", { name: "Predicted Winner" })).not.toBeNull();
    expect(legend.classList.contains("section-note")).toBe(true);
  });

  it("colors only the Final Score cell of a recent game by prediction result", () => {
    const recent = [
      { id: 1, date: "2026-10-22", homeTeam: "Alpha", awayTeam: "Beta", homeScore: 110, awayScore: 90 },
      { id: 2, date: "2026-10-23", homeTeam: "Gamma", awayTeam: "Delta", homeScore: 80, awayScore: 95 },
    ];
    const scores = new Map([
      ["Alpha", "100"],
      ["Beta", "50"],
      ["Gamma", "100"],
      ["Delta", "50"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, recent }} scores={scores} />);

    const correct = screen.getByText("90 - 110");
    const incorrect = screen.getByText("95 - 80");
    expect(correct.classList.contains("pick-correct")).toBe(true);
    expect(incorrect.classList.contains("pick-incorrect")).toBe(true);
    expect(correct.closest("tr")?.classList.contains("pick-correct")).toBe(false);
    expect(incorrect.closest("tr")?.classList.contains("pick-incorrect")).toBe(false);
    const incorrectCells = Array.from(screen.getByText("2026-10-23").closest("tr")?.querySelectorAll("td") ?? []);
    expect(incorrectCells).toHaveLength(3);
    expect(incorrectCells.every((cell) => cell.classList.contains("pick-incorrect"))).toBe(true);
    expect(screen.getByText("2026-10-22").classList.contains("pick-incorrect")).toBe(false);
  });

  it("shows each team's h2h price next to its name in the upcoming matchup and in the header", () => {
    const upcoming = [
      {
        id: 1,
        date: "2026-10-30",
        homeTeam: "Alpha",
        awayTeam: "Beta",
        homeScore: null,
        awayScore: null,
        h2h: { home: -150, away: 130 },
      },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    expect(screen.getByText("AWAY (H2H,NETWORK SCORE) AT HOME (H2H,NETWORK SCORE)")).toBeTruthy();
    expect(screen.getByText(/Beta \(\+130,/)).toBeTruthy();
    expect(screen.getByText(/at Alpha \(-150,/)).toBeTruthy();
  });

  it("shows -- next to each team in the recent matchup when no h2h prices exist", () => {
    const recent = [
      { id: 3, date: "2026-10-22", homeTeam: "Alpha", awayTeam: "Beta", homeScore: 100, awayScore: 90, h2h: null },
    ];
    render(<PredictionTables schedule={{ ...schedule, recent }} scores={new Map()} />);
    fireEvent.click(screen.getByText(/Recent games/));

    const recentTable = screen.getByText("2026-10-22").closest("table") as HTMLElement;
    expect(within(recentTable).getByText(/Beta \(--,/)).toBeTruthy();
    expect(within(recentTable).getByText(/at Alpha \(--,/)).toBeTruthy();
    expect(within(recentTable).queryByRole("columnheader", { name: "h2h" })).toBeNull();
  });

  it("links the game date to the bookmaker event link and each price to its outcome link", () => {
    const upcoming = [
      {
        id: 4,
        date: "2026-10-30",
        homeTeam: "Alpha",
        awayTeam: "Beta",
        homeScore: null,
        awayScore: null,
        h2h: {
          home: -150,
          away: 130,
          event_link: "https://book.example/event",
          home_link: "https://book.example/alpha",
          away_link: "https://book.example/beta",
        },
      },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    expect(screen.getByRole("link", { name: "2026-10-30" }).getAttribute("href")).toBe("https://book.example/event");
    expect(screen.getByRole("link", { name: "+130" }).getAttribute("href")).toBe("https://book.example/beta");
    expect(screen.getByRole("link", { name: "-150" }).getAttribute("href")).toBe("https://book.example/alpha");
    expect(screen.getByRole("link", { name: "2026-10-30" }).classList.contains("odds-link")).toBe(true);
  });

  it("renders no links when the odds have no bookmaker links", () => {
    const upcoming = [
      {
        id: 5,
        date: "2026-10-30",
        homeTeam: "Alpha",
        awayTeam: "Beta",
        homeScore: null,
        awayScore: null,
        h2h: { home: -150, away: 130 },
      },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });

  it("flags an upcoming row green when the predicted winner is a positive-priced underdog", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null, h2h: { home: -150, away: 130 } },
      { id: 2, date: "2026-10-31", homeTeam: "Gamma", awayTeam: "Delta", homeScore: null, awayScore: null, h2h: { home: -150, away: 130 } },
    ];
    const scores = new Map([
      ["Beta", "101"],
      ["Alpha", "50"],
      ["Gamma", "101"],
      ["Delta", "50"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={scores} />);

    expect(screen.getByText("2026-10-30").closest("td")?.classList.contains("upset-cell")).toBe(true);
    expect(screen.getByText("2026-10-30").closest("tr")?.querySelector("td:nth-child(2)")?.classList.contains("upset-cell")).toBe(true);
    expect(screen.getByText("2026-10-31").closest("td")?.classList.contains("upset-cell")).toBe(false);
    expect(screen.getByText("UPSET").classList.contains("upset-pill")).toBe(true);
  });

  it("uses a smaller font class for the upcoming games table", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null, h2h: null },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    const table = screen.getByText("2026-10-30").closest("table");
    expect(table?.classList.contains("upcoming-table")).toBe(true);
  });
});
