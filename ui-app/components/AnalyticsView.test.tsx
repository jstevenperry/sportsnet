import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { AnalyticsView } from "@/components/AnalyticsView";
import type { Responder } from "@/lib/types";

const summary = {
  sport: "nba",
  totalNetworks: 3,
  networksByTrainingYear: [
    { year: 2022, networkCount: 2 },
    { year: 2023, networkCount: 3 },
  ],
  networksByEvaluationYear: [{ year: 2024, networkCount: 3 }],
  networksByTrainingYears: [{ years: [2022, 2023], networkCount: 2 }],
  networksByEvaluationYears: [],
};

const sportsneurd: Responder = {
  kind: "sportsneurd",
  port: 8290,
  status: { port: 8290, startedAtMillis: 0, runs: [] },
};

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("AnalyticsView", () => {
  it("shows the total and per-year counts from the first SportsNeurd process", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, summary));
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AnalyticsView
        sport="nba"
        baseUrl="http://localhost"
        responders={[{ kind: "unknown", port: 8287 }, sportsneurd]}
        refreshIntervalMs={30000}
        onRefreshIntervalChange={() => {}}
      />,
    );

    expect(await screen.findByText("Total networks")).toBeTruthy();
    expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8290/nba/networks/summary",
      expect.anything(),
    );
    expect(screen.getByLabelText("2022: 2 networks")).toBeTruthy();
    expect(screen.getByLabelText("2023: 3 networks")).toBeTruthy();
    expect(screen.getByText("2024")).toBeTruthy();
    expect(screen.queryByText("Networks by exact training years")).toBeNull();
    expect(screen.queryByText("Networks by exact evaluation years")).toBeNull();
    const evalChart = screen.getByRole("img", { name: "Networks by evaluation year" });
    expect(evalChart).toBeTruthy();
    expect(screen.getByLabelText("2024: 3 networks")).toBeTruthy();
    expect(document.querySelector(".lcars-table")).toBeNull();
  });

  it("refetches the summary on the refresh interval", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, summary));
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AnalyticsView
        sport="nba"
        baseUrl="http://localhost"
        responders={[sportsneurd]}
        refreshIntervalMs={50}
        onRefreshIntervalChange={() => {}}
      />,
    );

    await waitFor(() => expect(fetchMock.mock.calls.length).toBeGreaterThanOrEqual(3));
  });

  it("shows an inline spinner while a background refresh is in flight", async () => {
    let calls = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(() => {
        calls += 1;
        return calls === 1
          ? Promise.resolve(jsonResponse(200, summary))
          : new Promise<Response>(() => {});
      }),
    );

    render(
      <AnalyticsView
        sport="nba"
        baseUrl="http://localhost"
        responders={[sportsneurd]}
        refreshIntervalMs={50}
        onRefreshIntervalChange={() => {}}
      />,
    );

    expect(await screen.findByText("Total networks")).toBeTruthy();
    expect(await screen.findByRole("img", { name: "Refreshing network summary" })).toBeTruthy();
    expect(screen.getByText("Refreshing...")).toBeTruthy();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("shows a spinner while the summary loads", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));

    render(<AnalyticsView sport="nba" baseUrl="http://localhost" responders={[sportsneurd]} refreshIntervalMs={30000} onRefreshIntervalChange={() => {}} />);

    const status = screen.getByRole("status");
    expect(status.textContent).toContain("Loading network summary");
    expect(status.classList.contains("loading-overlay")).toBe(true);
    expect(status.querySelector(".spinner")).not.toBeNull();
  });

  it("asks for a running process when none is found", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    render(<AnalyticsView sport="nba" baseUrl="http://localhost" responders={[]} refreshIntervalMs={30000} onRefreshIntervalChange={() => {}} />);

    expect(screen.getByText("No SportsNeurd process is running.")).toBeTruthy();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows the request error", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => jsonResponse(500, { message: "disk unavailable" })));

    render(<AnalyticsView sport="nba" baseUrl="http://localhost" responders={[sportsneurd]} refreshIntervalMs={30000} onRefreshIntervalChange={() => {}} />);

    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("disk unavailable"));
  });
});
