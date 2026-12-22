import type { PredictionSchedule } from "@/lib/predictions";
import type { FetchLike } from "@/lib/types";

interface FetchScheduleInput {
  baseUrl: string;
  port: number;
  sport: string;
  lookbackDays: number;
  fetchImpl?: FetchLike;
}

export async function fetchSchedule({
  baseUrl,
  port,
  sport,
  lookbackDays,
  fetchImpl = fetch,
}: FetchScheduleInput): Promise<PredictionSchedule> {
  const url = `${baseUrl}:${port}/${sport}/predictions/schedule?lookbackDays=${lookbackDays}`;
  let response: Response;
  try {
    response = await fetchImpl(url, { method: "GET", headers: { Accept: "application/json" } });
  } catch {
    throw new Error(`Could not reach SportsNeurd on port ${port}.`);
  }
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  return (await response.json()) as PredictionSchedule;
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
