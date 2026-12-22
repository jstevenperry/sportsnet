export interface AppConfig {
  baseUrl: string;
  portStart: number;
  portEnd: number;
  pollIntervalMs: number;
  portTimeoutMs: number;
  sports: string[];
}

export type RawConfig = Partial<Record<keyof AppConfig, string | undefined>>;

const DEFAULT_SPORTS = "mlb,nfl,ncaabb,cfb,nba";

function blankToDefault(value: string | undefined, fallback: string): string {
  const trimmed = value?.trim();
  return trimmed ? trimmed : fallback;
}

function parsePositiveInteger(name: string, raw: string): number {
  if (!/^\d+$/.test(raw) || Number(raw) < 1) {
    throw new Error(`${name} must be a positive integer, got "${raw}"`);
  }
  return Number(raw);
}

export function readConfig(raw: RawConfig): AppConfig {
  const portStart = parsePositiveInteger(
    "portStart",
    blankToDefault(raw.portStart, "8287"),
  );
  const portEnd = parsePositiveInteger(
    "portEnd",
    blankToDefault(raw.portEnd, "8400"),
  );
  if (portEnd < portStart) {
    throw new Error(`portEnd (${portEnd}) must be >= portStart (${portStart})`);
  }

  return {
    baseUrl: blankToDefault(raw.baseUrl, "http://localhost").replace(/\/+$/, ""),
    portStart,
    portEnd,
    pollIntervalMs: parsePositiveInteger(
      "pollIntervalMs",
      blankToDefault(raw.pollIntervalMs, "2000"),
    ),
    portTimeoutMs: parsePositiveInteger(
      "portTimeoutMs",
      blankToDefault(raw.portTimeoutMs, "500"),
    ),
    sports: blankToDefault(raw.sports, DEFAULT_SPORTS)
      .split(",")
      .map((sport) => sport.trim())
      .filter(Boolean),
  };
}

export const config = readConfig({
  baseUrl: process.env.NEXT_PUBLIC_SPORTSNEURD_BASE_URL,
  portStart: process.env.NEXT_PUBLIC_SPORTSNEURD_PORT_START,
  portEnd: process.env.NEXT_PUBLIC_SPORTSNEURD_PORT_END,
  pollIntervalMs: process.env.NEXT_PUBLIC_SPORTSNEURD_POLL_INTERVAL_MS,
  portTimeoutMs: process.env.NEXT_PUBLIC_SPORTSNEURD_PORT_TIMEOUT_MS,
  sports: process.env.NEXT_PUBLIC_SPORTSNEURD_SPORTS,
});
