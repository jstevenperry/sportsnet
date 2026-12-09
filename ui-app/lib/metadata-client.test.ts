import { describe, expect, it, vi } from "vitest";
import { fetchNetworksMetadata } from "@/lib/metadata-client";

const fields = [
  {
    name: "years_to_train",
    alias: "yearsToTrainNetwork",
    type: "array",
    required: true,
    default: null,
    choices: null,
  },
];

describe("fetchNetworksMetadata", () => {
  it("requests the metadata route for the sport on the given port", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ fields }), { status: 200 }),
    );

    const result = await fetchNetworksMetadata(
      "http://localhost",
      8287,
      "mlb",
      fetchImpl,
    );

    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/mlb/networks/metadata",
      expect.anything(),
    );
    expect(result).toEqual(fields);
  });

  it("throws when the response is not ok", async () => {
    const fetchImpl = vi.fn(async () => new Response("nope", { status: 500 }));

    await expect(
      fetchNetworksMetadata("http://localhost", 8287, "mlb", fetchImpl),
    ).rejects.toThrow(/500/);
  });

  it("throws when the body has no fields array", async () => {
    const fetchImpl = vi.fn(
      async () => new Response(JSON.stringify({ other: 1 }), { status: 200 }),
    );

    await expect(
      fetchNetworksMetadata("http://localhost", 8287, "mlb", fetchImpl),
    ).rejects.toThrow(/fields/);
  });
});
