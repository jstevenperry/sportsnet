import type { FetchLike } from "@/lib/types";

export type CancelResult = { ok: true } | { ok: false; message: string };

export async function cancelRun(
  baseUrl: string,
  port: number,
  correlationId: string,
  fetchImpl: FetchLike = fetch,
): Promise<CancelResult> {
  let response: Response;
  try {
    response = await fetchImpl(
      `${baseUrl}:${port}/status/runs/${encodeURIComponent(correlationId)}/cancel`,
      { method: "POST" },
    );
  } catch {
    return { ok: false, message: `Could not reach SportsNeurd on port ${port}.` };
  }
  if (response.status === 202) {
    return { ok: true };
  }
  if (response.status === 409) {
    return { ok: false, message: "This run cannot be cancelled." };
  }
  return {
    ok: false,
    message: `Cancel failed with status ${response.status}.`,
  };
}
