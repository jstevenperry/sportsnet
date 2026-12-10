import { describe, expect, it, vi } from "vitest";
import { cancelRun } from "@/lib/cancel-client";

const respond = (status: number) =>
  vi.fn(async () => new Response(null, { status }));

describe("cancelRun", () => {
  it("sends POST to the cancel route and succeeds on 202", async () => {
    const fetchImpl = respond(202);

    const result = await cancelRun("http://localhost", 8287, "batch-1", fetchImpl);

    expect(result).toEqual({ ok: true });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/status/runs/batch-1/cancel",
      { method: "POST" },
    );
  });

  it("reports a conflict when the run cannot be cancelled", async () => {
    const result = await cancelRun("http://localhost", 8287, "batch-1", respond(409));

    expect(result).toEqual({
      ok: false,
      message: "This run cannot be cancelled.",
    });
  });

  it("reports an unreachable process", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("network down");
    });

    const result = await cancelRun("http://localhost", 8287, "batch-1", fetchImpl);

    expect(result.ok).toBe(false);
  });
});
