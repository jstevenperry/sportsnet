import type { FetchLike, Responder } from "@/lib/types";

export interface YearCount {
  year: number;
  networkCount: number;
}

export interface YearSetCount {
  years: number[];
  networkCount: number;
}

export interface NetworkSummary {
  sport: string;
  totalNetworks: number;
  networksByTrainingYear: YearCount[];
  networksByEvaluationYear: YearCount[];
  networksByTrainingYears: YearSetCount[];
  networksByEvaluationYears: YearSetCount[];
}

/** Returns the lowest port that hosts a SportsNeurd process, or null when none does. */
export function pickSportsneurdPort(responders: Responder[]): number | null {
  const ports = responders
    .filter((responder) => responder.kind === "sportsneurd")
    .map((responder) => responder.port);
  return ports.length > 0 ? Math.min(...ports) : null;
}

interface FetchNetworkSummaryInput {
  baseUrl: string;
  port: number;
  sport: string;
  fetchImpl?: FetchLike;
}

export async function fetchNetworkSummary({
  baseUrl,
  port,
  sport,
  fetchImpl = fetch,
}: FetchNetworkSummaryInput): Promise<NetworkSummary> {
  const url = `${baseUrl}:${port}/${sport}/networks/summary`;
  let response: Response;
  try {
    response = await fetchImpl(url, { method: "GET", headers: { Accept: "application/json" } });
  } catch {
    throw new Error(`Could not reach SportsNeurd on port ${port}.`);
  }
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  return (await response.json()) as NetworkSummary;
}

async function errorMessage(response: Response): Promise<string> {
  const fallback = `Request failed with status ${response.status}.`;
  try {
    const body = (await response.json()) as { message?: unknown };
    return typeof body.message === "string" ? body.message : fallback;
  } catch {
    return fallback;
  }
}
