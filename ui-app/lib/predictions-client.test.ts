import { describe, expect, it, vi } from "vitest";
import { fetchSchedule } from "@/lib/predictions-client";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("fetchSchedule", () => {
  it("requests the schedule with the lookback window", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse(200, { tournamentYear: 2026 }));

    const schedule = await fetchSchedule({
      baseUrl: "http://localhost",
      port: 8001,
      sport: "nba",
      lookbackDays: 14,
      fetchImpl,
    });

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8001/nba/predictions/schedule?lookbackDays=14",
      expect.objectContaining({ method: "GET" }),
    );
    expect(schedule.tournamentYear).toBe(2026);
  });

  it("surfaces the backend validation message", async () => {
    const fetchImpl = vi.fn(async () =>
      jsonResponse(400, { message: "lookbackDays reaches before the start of season 2026" }),
    );

    await expect(
      fetchSchedule({ baseUrl: "http://localhost", port: 8001, sport: "nba", lookbackDays: 400, fetchImpl }),
    ).rejects.toThrow("reaches before the start of season 2026");
  });

  it("reports an unreachable process", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("network down");
    });

    await expect(
      fetchSchedule({ baseUrl: "http://localhost", port: 8001, sport: "nba", lookbackDays: 7, fetchImpl }),
    ).rejects.toThrow("Could not reach SportsNeurd on port 8001.");
  });
});
