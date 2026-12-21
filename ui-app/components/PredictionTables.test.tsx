// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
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

  it("shows the CURB STOMP select above the Matchup header and ROAD WIN above Predicted Winner", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    const select = screen.getByRole("combobox", { name: "Curb stomp factor" });
    const controlRow = select.closest("tr") as HTMLTableRowElement;
    const matchupRow = screen.getByRole("columnheader", { name: /Matchup/ }).closest("tr") as HTMLTableRowElement;
    expect(controlRow.compareDocumentPosition(matchupRow) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const matchupIndex = Array.from(matchupRow.children).indexOf(screen.getByRole("columnheader", { name: /Matchup/ }));
    expect(select.closest("th")).toBe(controlRow.children[matchupIndex]);
    const roadWin = screen.getByText("ROAD WIN");
    expect(roadWin.closest("th")).toBe(controlRow.children[2]);
    expect(roadWin.closest("th")?.querySelector("select")).toBeNull();
  });

  it("shows the controls even when there are no upcoming games", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} />);

    expect(screen.getByRole("combobox", { name: "Curb stomp factor" })).not.toBeNull();
    expect(screen.getByText("ROAD WIN")).not.toBeNull();
  });

  it("shows the AWAY AT HOME legend in the Matchup column header", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
    ];
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={new Map()} />);

    const legend = screen.getByText("AWAY (NETWORK SCORE) AT HOME (NETWORK SCORE)");
    expect(legend.closest("th")?.textContent).toContain("Matchup");
    expect(screen.getByRole("columnheader", { name: "Predicted Winner" })).not.toBeNull();
    expect(legend.classList.contains("section-note")).toBe(true);
  });

  it("highlights an upcoming matchup whose network scores differ by more than a factor of 10", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
      { id: 2, date: "2026-10-31", homeTeam: "Gamma", awayTeam: "Delta", homeScore: null, awayScore: null },
    ];
    const scores = new Map([
      ["Alpha", "100"],
      ["Beta", "5"],
      ["Gamma", "100"],
      ["Delta", "50"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={scores} />);

    const curbStomp = screen.getByRole("combobox", { name: "Curb stomp factor" });
    expect(curbStomp.classList.contains("curb-stomp")).toBe(true);
    fireEvent.change(curbStomp, { target: { value: "10" } });
    const cells = screen.getAllByText(/ at /);
    expect(cells[0].classList.contains("curb-stomp")).toBe(true);
    expect(cells[1].classList.contains("curb-stomp")).toBe(false);
  });

  it("re-highlights matchups when the user picks a larger curb stomp factor", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
    ];
    const scores = new Map([
      ["Alpha", "100"],
      ["Beta", "5"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={scores} />);

    const cell = screen.getByText(/ at /);
    expect(cell.classList.contains("curb-stomp")).toBe(false);
    fireEvent.change(screen.getByRole("combobox", { name: "Curb stomp factor" }), { target: { value: "10" } });
    expect(cell.classList.contains("curb-stomp")).toBe(true);
    fireEvent.change(screen.getByRole("combobox", { name: "Curb stomp factor" }), { target: { value: "100" } });
    expect(cell.classList.contains("curb-stomp")).toBe(false);
  });

  it("defaults the curb stomp factor to 100 and offers 10000", () => {
    render(<PredictionTables schedule={schedule} scores={new Map()} />);

    const select = screen.getByRole<HTMLSelectElement>("combobox", { name: "Curb stomp factor" });
    expect(select.value).toBe("100");
    expect(Array.from(select.options).map((option) => option.value)).toEqual(["10", "100", "1000", "10000"]);
  });

  it("shows a NAIL BITER dropdown next to ROAD WIN and tints a close matchup red", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
      { id: 2, date: "2026-10-31", homeTeam: "Gamma", awayTeam: "Delta", homeScore: null, awayScore: null },
    ];
    const scores = new Map([
      ["Alpha", "105"],
      ["Beta", "100"],
      ["Gamma", "150"],
      ["Delta", "100"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={scores} />);

    const nailBiter = screen.getByRole<HTMLSelectElement>("combobox", { name: "Nail biter threshold" });
    expect(nailBiter.classList.contains("nail-biter")).toBe(true);
    expect(nailBiter.value).toBe("50");
    expect(Array.from(nailBiter.options).map((option) => option.value)).toEqual(["10", "20", "30", "50", "100"]);
    expect(nailBiter.closest("th")).toBe(screen.getByRole("combobox", { name: "Curb stomp factor" }).closest("th"));
    const cells = screen.getAllByText(/ at /);
    expect(cells[0].classList.contains("nail-biter")).toBe(true);
    expect(cells[1].classList.contains("nail-biter")).toBe(false);
  });

  it("re-flags matchups when the user changes the nail biter percent", () => {
    const upcoming = [
      { id: 1, date: "2026-10-30", homeTeam: "Alpha", awayTeam: "Beta", homeScore: null, awayScore: null },
    ];
    const scores = new Map([
      ["Alpha", "140"],
      ["Beta", "100"],
    ]);
    render(<PredictionTables schedule={{ ...schedule, upcoming }} scores={scores} />);

    const cell = screen.getByText(/ at /);
    expect(cell.classList.contains("nail-biter")).toBe(true);
    fireEvent.change(screen.getByRole("combobox", { name: "Nail biter threshold" }), { target: { value: "30" } });
    expect(cell.classList.contains("nail-biter")).toBe(false);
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
});
