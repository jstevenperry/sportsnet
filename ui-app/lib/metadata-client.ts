import type { FetchLike } from "@/lib/types";

export interface FieldMeta {
  name: string;
  alias: string;
  type: string;
  required: boolean;
  default: unknown;
  choices: string[] | null;
}

export async function fetchNetworksMetadata(
  baseUrl: string,
  port: number,
  sport: string,
  fetchImpl: FetchLike = fetch,
): Promise<FieldMeta[]> {
  const response = await fetchImpl(
    `${baseUrl}:${port}/${sport}/networks/metadata`,
    { headers: { Accept: "application/json" } },
  );
  if (!response.ok) {
    throw new Error(`Metadata request failed with status ${response.status}.`);
  }
  const body: unknown = await response.json();
  if (
    typeof body !== "object" ||
    body === null ||
    !Array.isArray((body as { fields?: unknown }).fields)
  ) {
    throw new Error("Metadata response has no fields array.");
  }
  return (body as { fields: FieldMeta[] }).fields;
}
