import type { FetchLike } from "@/lib/types";

export async function fetchTrainingYears(
  baseUrl: string,
  port: number,
  sport: string,
  fetchImpl: FetchLike = fetch,
): Promise<number[]> {
  const response = await fetchImpl(`${baseUrl}:${port}/${sport}/trainingYears`, {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(await readErrorMessage(response));
  }
  const body: unknown = await response.json();
  if (!Array.isArray(body) || !body.every((y) => typeof y === "number")) {
    throw new Error("Training years response is not an array of numbers.");
  }
  return body;
}

async function readErrorMessage(response: Response): Promise<string> {
  const fallback = `Training years request failed with status ${response.status}.`;
  try {
    const parsed = (await response.json()) as { message?: unknown };
    return typeof parsed.message === "string" ? parsed.message : fallback;
  } catch {
    return fallback;
  }
}
