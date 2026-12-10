import { afterEach, describe, expect, it, vi } from "vitest";
import { scanPorts, startPolling } from "@/lib/scanner";
import type { Responder } from "@/lib/types";

const statusBody = { port: 8287, runs: [] };

function routeFetch(routes: Record<string, () => Promise<Response>>) {
  return vi.fn(async (url: string) => {
    const route = routes[url];
    if (!route) {
      throw new TypeError("fetch failed");
    }
    return route();
  });
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("scanPorts", () => {
  it("probes every port in the inclusive range and keeps only responders", async () => {
    const fetchImpl = routeFetch({
      "http://localhost:8287/status": async () =>
        new Response(JSON.stringify(statusBody), { status: 200 }),
      "http://localhost:8288/status": async () =>
        new Response("<html>", { status: 200 }),
    });

    const results: Responder[] = await scanPorts({
      baseUrl: "http://localhost",
      portStart: 8287,
      portEnd: 8290,
      timeoutMs: 500,
      fetchImpl,
    });

    expect(fetchImpl).toHaveBeenCalledTimes(4);
    expect(results).toEqual([
      { kind: "sportsnet", port: 8287, status: statusBody },
      { kind: "unknown", port: 8288 },
    ]);
  });
});

describe("startPolling", () => {
  it("scans immediately and then once per interval until stopped", async () => {
    vi.useFakeTimers();
    const scan = vi.fn(async (): Promise<Responder[]> => []);
    const onResults = vi.fn();

    const stop = startPolling({ scan, intervalMs: 2000, onResults });
    await vi.advanceTimersByTimeAsync(0);
    expect(scan).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(2000);
    expect(scan).toHaveBeenCalledTimes(2);
    expect(onResults).toHaveBeenCalledTimes(2);

    stop();
    await vi.advanceTimersByTimeAsync(10000);
    expect(scan).toHaveBeenCalledTimes(2);
  });

  it("does not start a new scan while one is still running", async () => {
    vi.useFakeTimers();
    let finish: (value: Responder[]) => void = () => {};
    const scan = vi.fn(
      () =>
        new Promise<Responder[]>((resolve) => {
          finish = resolve;
        }),
    );

    const stop = startPolling({ scan, intervalMs: 100, onResults: vi.fn() });
    await vi.advanceTimersByTimeAsync(500);
    expect(scan).toHaveBeenCalledTimes(1);

    finish([]);
    await vi.advanceTimersByTimeAsync(0);
    stop();
  });
});
