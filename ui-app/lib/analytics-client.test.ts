import { describe, expect, it, vi } from "vitest";
import { fetchNetworkSummary, pickSportsneurdPort } from "@/lib/analytics-client";
import type { Responder } from "@/lib/types";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("pickSportsneurdPort", () => {
  it("returns the lowest SportsNeurd port, skipping unknown responders", () => {
    const responders: Responder[] = [
      { kind: "unknown", port: 8287 },
      { kind: "sportsneurd", port: 8290, status: { port: 8290, startedAtMillis: 0, runs: [] } },
      { kind: "sportsneurd", port: 8295, status: { port: 8295, startedAtMillis: 0, runs: [] } },
    ];

    expect(pickSportsneurdPort(responders)).toBe(8290);
  });

  it("returns null when no SportsNeurd process is running", () => {
    expect(pickSportsneurdPort([{ kind: "unknown", port: 8287 }])).toBeNull();
  });
});

describe("fetchNetworkSummary", () => {
  it("requests the network summary for the sport on the given port", async () => {
    const summary = { sport: "nba", totalNetworks: 2 };
    const fetchImpl = vi.fn(async () => jsonResponse(200, summary));

    const result = await fetchNetworkSummary({
      baseUrl: "http://localhost",
      port: 8290,
      sport: "nba",
      fetchImpl,
    });

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8290/nba/networks/summary",
      expect.objectContaining({ method: "GET" }),
    );
    expect(result).toEqual(summary);
  });

  it("surfaces the backend message on failure", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse(404, { message: "unknown sport" }));

    await expect(
      fetchNetworkSummary({ baseUrl: "http://localhost", port: 8290, sport: "nba", fetchImpl }),
    ).rejects.toThrow("unknown sport");
  });
});
