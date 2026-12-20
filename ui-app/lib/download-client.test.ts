import { describe, expect, it, vi } from "vitest";
import {
  downloadYearOptions,
  fetchDownloadJob,
  seasonParam,
  seasonTypesFor,
  startDownload,
} from "@/lib/download-client";

describe("seasonTypesFor", () => {
  it("offers numbered season types for NFL", () => {
    expect(seasonTypesFor("NFL").map((type) => type.value)).toEqual(["1", "2", "3"]);
  });

  it("offers named season types for NBA, including play-in", () => {
    expect(seasonTypesFor("NBA").map((type) => type.value)).toEqual([
      "preseason",
      "regular",
      "ist",
      "playin",
      "playoffs",
    ]);
  });
});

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
  it("posts sport, season and season_type as query parameters", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ jobId: "job-1" }), { status: 202 }),
    );

    const result = await startDownload("http://localhost", 8287, "NFL", ["2008"], ["2"], fetchImpl);

    expect(result).toEqual({ ok: true, jobId: "job-1" });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/admin/downloads?sport=NFL&season=2008&season_type=2",
      { method: "POST" },
    );
  });

  it("sends several season types as one comma-separated parameter", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ jobId: "job-4" }), { status: 202 }),
    );

    await startDownload("http://localhost", 8287, "NBA", ["2008"], ["regular", "playoffs"], fetchImpl);

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/admin/downloads?sport=NBA&season=2008&season_type=regular%2Cplayoffs",
      { method: "POST" },
    );
  });

  it("sends an NBA season type name unchanged", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ jobId: "job-3" }), { status: 202 }),
    );

    await startDownload("http://localhost", 8287, "NBA", ["2008"], ["playin"], fetchImpl);

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/admin/downloads?sport=NBA&season=2008&season_type=playin",
      { method: "POST" },
    );
  });

  it("sends the selected season type", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ jobId: "job-2" }), { status: 202 }),
    );

    await startDownload("http://localhost", 8287, "NFL", ["2008"], ["3"], fetchImpl);

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/admin/downloads?sport=NFL&season=2008&season_type=3",
      { method: "POST" },
    );
  });

  it("reports the server message on failure", async () => {
    const fetchImpl = async () =>
      new Response(JSON.stringify({ message: "already running" }), { status: 409 });

    const result = await startDownload("http://localhost", 8287, "NFL", ["ALL"], ["2"], fetchImpl);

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
