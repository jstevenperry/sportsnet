import { describe, expect, it, vi } from "vitest";
import {
  downloadYearOptions,
  fetchDownloadJob,
  seasonParam,
  startDownload,
} from "@/lib/download-client";

describe("downloadYearOptions", () => {
  it("lists years from the current year down to 2000", () => {
    const years = downloadYearOptions(2026);
    expect(years[0]).toBe(2026);
    expect(years[years.length - 1]).toBe(2000);
    expect(years).toHaveLength(27);
  });
});

describe("seasonParam", () => {
  it("sends ALL when ALL is selected", () => {
    expect(seasonParam(["2010", "ALL"])).toBe("ALL");
  });

  it("sends sorted comma-separated years", () => {
    expect(seasonParam(["2010", "2008"])).toBe("2008,2010");
  });
});

describe("startDownload", () => {
  it("posts sport and season as query parameters without a season type", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ jobId: "job-1" }), { status: 202 }),
    );

    const result = await startDownload("http://localhost", 8287, "NFL", ["2008"], fetchImpl);

    expect(result).toEqual({ ok: true, jobId: "job-1" });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/admin/downloads?sport=NFL&season=2008",
      { method: "POST" },
    );
  });

  it("reports the server message on failure", async () => {
    const fetchImpl = async () =>
      new Response(JSON.stringify({ message: "already running" }), { status: 409 });

    const result = await startDownload("http://localhost", 8287, "NFL", ["ALL"], fetchImpl);

    expect(result).toEqual({ ok: false, message: "already running" });
  });
});

describe("fetchDownloadJob", () => {
  it("maps the job status, failed teams and last error", async () => {
    const fetchImpl = async () =>
      new Response(
        JSON.stringify({
          jobId: "job-1",
          state: "FAILED",
          filesWritten: 3,
          failedRequests: 1,
          failedTeams: [{ season: 2008, abbreviation: "DAL", error: "boom" }],
          lastError: "HTTP 401",
          elapsedSeconds: 12.5,
        }),
        { status: 200 },
      );

    const job = await fetchDownloadJob("http://localhost", 8287, "job-1", fetchImpl);

    expect(job).toEqual({
      jobId: "job-1",
      state: "FAILED",
      filesWritten: 3,
      failedRequests: 1,
      failedTeams: [{ season: 2008, abbreviation: "DAL", error: "boom" }],
      lastError: "HTTP 401",
      elapsedSeconds: 12.5,
    });
  });

  it("returns null when the process is unreachable", async () => {
    const fetchImpl = async () => {
      throw new TypeError("network down");
    };

    expect(await fetchDownloadJob("http://localhost", 8287, "job-1", fetchImpl)).toBeNull();
  });
});
