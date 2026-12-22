import type { FetchLike } from "@/lib/types";

export type DismissResult = { ok: true } | { ok: false; message: string };

export async function dismissRun(
  baseUrl: string,
  port: number,
  correlationId: string,
  fetchImpl: FetchLike = fetch,
): Promise<DismissResult> {
  let response: Response;
  try {
    response = await fetchImpl(
      `${baseUrl}:${port}/status/runs/${encodeURIComponent(correlationId)}`,
      { method: "DELETE" },
    );
  } catch {
    return { ok: false, message: `Could not reach SportsNeurd on port ${port}.` };
  }
  if (response.status === 204) {
    return { ok: true };
  }
  if (response.status === 409) {
    return { ok: false, message: "Cannot dismiss a run that is still active." };
  }
  return {
    ok: false,
    message: `Dismiss failed with status ${response.status}.`,
  };
}
