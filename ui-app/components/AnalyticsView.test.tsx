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

  it("shows the initial loading spinner in the heading without blocking the screen", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));

    render(<AnalyticsView sport="nba" baseUrl="http://localhost" responders={[sportsneurd]} refreshIntervalMs={30000} onRefreshIntervalChange={() => {}} />);

    const spinner = screen.getByRole("img", { name: "Loading network summary" });
    expect(screen.getByRole("heading", { name: /Analytics:/ }).contains(spinner)).toBe(true);
    expect(document.querySelector(".loading-overlay")).toBeNull();
    expect(screen.getByRole("combobox", { name: "Refresh interval" })).toHaveProperty("disabled", false);
  });

  it("retains a summary after leaving and returning without immediately refetching", async () => {
    const fetchMock = vi.fn(async () => jsonResponse(200, summary));
    vi.stubGlobal("fetch", fetchMock);
    const summaryCache = new Map();
    const props = {
      sport: "nba",
      baseUrl: "http://localhost",
      responders: [sportsneurd],
      refreshIntervalMs: 90000,
      onRefreshIntervalChange: () => {},
      summaryCache,
    };

    const { unmount } = render(<AnalyticsView {...props} />);
    expect(await screen.findByText("Total networks")).toBeTruthy();
    unmount();

    render(<AnalyticsView {...props} />);
    expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("keeps summaries separate by sport, backend, and port", async () => {
    const fetchMock = vi.fn(async (url: string) => jsonResponse(200, {
      ...summary, totalNetworks: url === "http://localhost:8290/nba/networks/summary" ? 3 : 7,
    }));
    vi.stubGlobal("fetch", fetchMock);
    const props = {
      sport: "nba", baseUrl: "http://localhost", responders: [sportsneurd],
      refreshIntervalMs: 90000, onRefreshIntervalChange: () => {}, summaryCache: new Map(),
    };
    const { rerender } = render(<AnalyticsView {...props} />);
    expect(await screen.findByText("3", { selector: "strong" })).toBeTruthy();

    rerender(<AnalyticsView {...props} sport="nfl" />);
    expect(screen.queryByText("3", { selector: "strong" })).toBeNull();
    expect(await screen.findByText("7", { selector: "strong" })).toBeTruthy();
    rerender(<AnalyticsView {...props} />);
    expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();

    rerender(<AnalyticsView {...props} baseUrl="http://other" />);
    expect(screen.queryByText("3", { selector: "strong" })).toBeNull();
    expect(await screen.findByText("7", { selector: "strong" })).toBeTruthy();
    rerender(<AnalyticsView {...props} responders={[{ ...sportsneurd, port: 8291 }]} />);
    expect(screen.queryByText("3", { selector: "strong" })).toBeNull();
    expect(await screen.findByText("7", { selector: "strong" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(4);
  });

  it("reuses a pending request when leaving and returning while loading", async () => {
    let finish!: (response: Response) => void;
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { finish = resolve; }));
    vi.stubGlobal("fetch", fetchMock);
    const summaryCache = new Map();
    const props = {
      sport: "nba", baseUrl: "http://localhost", responders: [sportsneurd],
      refreshIntervalMs: 90000, onRefreshIntervalChange: () => {}, summaryCache,
    };

    const { unmount } = render(<AnalyticsView {...props} />);
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    unmount();
    render(<AnalyticsView {...props} />);
    expect(screen.getByRole("img", { name: "Loading network summary" })).toBeTruthy();

    finish(jsonResponse(200, summary));
    expect(await screen.findByText("3", { selector: "strong" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("shows cached data while refreshing it after the interval has passed", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(200, summary))
      .mockImplementation(() => new Promise<Response>(() => {}));
    vi.stubGlobal("fetch", fetchMock);
    const summaryCache = new Map();
    const props = {
      sport: "nba", baseUrl: "http://localhost", responders: [sportsneurd],
      refreshIntervalMs: 50, onRefreshIntervalChange: () => {}, summaryCache,
    };
    const { unmount } = render(<AnalyticsView {...props} />);
    expect(await screen.findByText("Total networks")).toBeTruthy();
    unmount();
    await new Promise((resolve) => setTimeout(resolve, 60));

    render(<AnalyticsView {...props} />);
    expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();
    expect(await screen.findByRole("img", { name: "Refreshing network summary" })).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("retains the last summary and shows an error when a refresh fails", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(jsonResponse(200, summary))
      .mockResolvedValue(jsonResponse(500, { message: "disk unavailable" }));
    vi.stubGlobal("fetch", fetchMock);

    render(
      <AnalyticsView sport="nba" baseUrl="http://localhost" responders={[sportsneurd]} refreshIntervalMs={50} onRefreshIntervalChange={() => {}} />,
    );

    expect(await screen.findByText("Total networks")).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain("disk unavailable");
    expect(screen.getByText("3", { selector: "strong" })).toBeTruthy();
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
