import { afterEach, describe, expect, it, vi } from "vitest";
import { formatStartedAt, probePort } from "@/lib/status-client";

const BASE = "http://localhost";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

afterEach(() => {
  vi.restoreAllMocks();
});

describe("probePort", () => {
  it("identifies a SportsNeurd process from a status body with port and runs", async () => {
    const status = {
      port: 8287,
      runs: [
        {
          state: "IDLE",
          runType: null,
          sport: null,
          correlationId: null,
          startedAtMillis: null,
          endedAtMillis: null,
          activity: null,
          progress: null,
          outcome: null,
        },
      ],
    };
    const fetchImpl = vi.fn(async () => jsonResponse(status));

    const result = await probePort(BASE, 8287, 500, fetchImpl);

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/status",
      expect.objectContaining({ method: "GET" }),
    );
    expect(result).toEqual({ kind: "sportsneurd", port: 8287, status });
  });

  it("lists a responder with a non-JSON body as unknown", async () => {
    const fetchImpl = vi.fn(
      async () => new Response("hello", { status: 200 }),
    );

    expect(await probePort(BASE, 8290, 500, fetchImpl)).toEqual({
      kind: "unknown",
      port: 8290,
    });
  });

  it("lists a JSON body without a runs array as unknown", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ port: 8291 }));

    expect(await probePort(BASE, 8291, 500, fetchImpl)).toEqual({
      kind: "unknown",
      port: 8291,
    });
  });

  it("lists an HTTP error response as unknown", async () => {
    const fetchImpl = vi.fn(async () => jsonResponse({ error: "nope" }, 404));

    expect(await probePort(BASE, 8292, 500, fetchImpl)).toEqual({
      kind: "unknown",
      port: 8292,
    });
  });

  it("returns null when nothing is listening", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("fetch failed");
    });

    expect(await probePort(BASE, 8293, 500, fetchImpl)).toBeNull();
  });

  it("returns null when the responder does not answer within the timeout", async () => {
    const fetchImpl = vi.fn(
      (_url: unknown, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () =>
            reject(new DOMException("aborted", "AbortError")),
          );
        }),
    );

    expect(await probePort(BASE, 8294, 20, fetchImpl)).toBeNull();
  });
});

describe("formatStartedAt", () => {
  it("formats the process start time as local MM/DD/YYYY HH:MM", () => {
    const date = new Date(2026, 11, 22, 9, 5);

    expect(formatStartedAt(date.getTime())).toBe("12/22/2026 09:05");
  });
});
