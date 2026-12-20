import type { FetchLike } from "@/lib/types";

export const ALL_SEASONS = "ALL";
export const FIRST_DOWNLOAD_YEAR = 2000;
// Must match the default in python-app/src/sportsnet/adapters/balldontlie.py.
export const DOWNLOAD_REQUEST_INTERVAL_SECONDS = 15;

export function downloadEtaSeconds(current: number, total: number): number {
  // The in-flight request counts as one interval, so the counter does not reach 0 before the last request ends.
  return (Math.max(0, total - current) + 1) * DOWNLOAD_REQUEST_INTERVAL_SECONDS;
}

export const SEASON_TYPES_BY_SPORT: Readonly<
  Record<string, ReadonlyArray<{ value: string; label: string }>>
> = {
  NFL: [
    { value: "1", label: "Preseason (1)" },
    { value: "2", label: "Regular season (2)" },
    { value: "3", label: "Postseason (3)" },
  ],
  NBA: [
    { value: "preseason", label: "Preseason" },
    { value: "regular", label: "Regular season" },
    { value: "ist", label: "In-season tournament" },
    { value: "playin", label: "Play-in" },
    { value: "playoffs", label: "Playoffs" },
  ],
};

export function seasonTypesFor(
  sport: string,
): ReadonlyArray<{ value: string; label: string }> {
  return SEASON_TYPES_BY_SPORT[sport.toUpperCase()] ?? SEASON_TYPES_BY_SPORT.NFL;
}

export function defaultSeasonTypeFor(sport: string): string {
  return sport.toUpperCase() === "NBA" ? "regular" : "2";
}

export const SEASON_TYPE_LABELS: ReadonlyArray<{ value: string; label: string }> = [
  ...SEASON_TYPES_BY_SPORT.NFL,
  ...SEASON_TYPES_BY_SPORT.NBA,
];

export interface DownloadFailedTeam {
  season: number;
  abbreviation: string;
  error: string;
}

export interface DownloadJobDetails {
  jobId: string;
  state: string;
  filesWritten: number;
  failedRequests: number;
  failedTeams: DownloadFailedTeam[];
  lastError: string | null;
  elapsedSeconds: number;
}

export type DownloadStartResult =
  | { ok: true; jobId: string }
  | { ok: false; message: string };

export function downloadYearOptions(currentYear: number): number[] {
  const years: number[] = [];
  for (let year = currentYear; year >= FIRST_DOWNLOAD_YEAR; year -= 1) {
    years.push(year);
  }
  return years;
}

export function seasonParam(selected: string[]): string {
  if (selected.includes(ALL_SEASONS)) return ALL_SEASONS;
  return [...selected].sort((a, b) => Number(a) - Number(b)).join(",");
}

export async function startDownload(
  baseUrl: string,
  port: number,
  sport: string,
  seasons: string[],
  seasonTypes: string[],
  fetchImpl: FetchLike = fetch,
): Promise<DownloadStartResult> {
  const params = new URLSearchParams({
    sport,
    season: seasonParam(seasons),
    season_type: seasonTypes.join(","),
  });
  let response: Response;
  try {
    response = await fetchImpl(`${baseUrl}:${port}/admin/downloads?${params}`, {
      method: "POST",
    });
  } catch {
    return { ok: false, message: `Could not reach SportsNet on port ${port}.` };
  }
  const body: unknown = await response.json().catch(() => null);
  if (response.status === 202 && isRecord(body) && typeof body.jobId === "string") {
    return { ok: true, jobId: body.jobId };
  }
  const message =
    isRecord(body) && typeof body.message === "string"
      ? body.message
      : `Download failed with status ${response.status}.`;
  return { ok: false, message };
}

export async function fetchDownloadJob(
  baseUrl: string,
  port: number,
  jobId: string,
  fetchImpl: FetchLike = fetch,
): Promise<DownloadJobDetails | null> {
  try {
    const response = await fetchImpl(
      `${baseUrl}:${port}/admin/downloads/${encodeURIComponent(jobId)}`,
      { method: "GET" },
    );
    if (!response.ok) return null;
    const body: unknown = await response.json();
    return isRecord(body) ? toDetails(body) : null;
  } catch {
    return null;
  }
}

function toDetails(body: Record<string, unknown>): DownloadJobDetails {
  const failed = Array.isArray(body.failedTeams) ? body.failedTeams : [];
  return {
    jobId: String(body.jobId ?? ""),
    state: String(body.state ?? ""),
    filesWritten: Number(body.filesWritten ?? 0),
    failedRequests: Number(body.failedRequests ?? 0),
    failedTeams: failed
      .filter(isRecord)
      .map((entry) => ({
        season: Number(entry.season ?? 0),
        abbreviation: String(entry.abbreviation ?? ""),
        error: String(entry.error ?? ""),
      })),
    lastError: typeof body.lastError === "string" ? body.lastError : null,
    elapsedSeconds: Number(body.elapsedSeconds ?? 0),
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
