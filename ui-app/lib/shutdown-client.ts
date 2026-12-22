export type ShutdownResult = { ok: true } | { ok: false; message: string };

export async function requestShutdown(
  baseUrl: string,
  port: number,
  fetchImpl: (url: string, init?: RequestInit) => Promise<Response> = fetch,
): Promise<ShutdownResult> {
  let response: Response;
  try {
    response = await fetchImpl(`${baseUrl}:${port}/status/shutdown`, {
      method: "POST",
    });
  } catch {
    return { ok: false, message: `Could not reach SportsNeurd on port ${port}.` };
  }
  if (response.status === 202) {
    return { ok: true };
  }
  if (response.status === 409) {
    return { ok: false, message: "Cannot shut down while runs are active." };
  }
  return {
    ok: false,
    message: `Shutdown failed with status ${response.status}.`,
  };
}
