import type { FetchLike } from "@/lib/types";

export async function fetchTournamentYears(
  baseUrl: string,
  port: number,
  sport: string,
  fetchImpl: FetchLike = fetch,
): Promise<number[]> {
  const response = await fetchImpl(`${baseUrl}:${port}/${sport}/tournamentYears`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`Tournament years request failed with status ${response.status}.`);
  }
  const body: unknown = await response.json();
  if (!Array.isArray(body) || !body.every((item) => Number.isInteger(item))) {
    throw new Error("Tournament years response is not a list of tournament years.");
  }
  return body as number[];
}
