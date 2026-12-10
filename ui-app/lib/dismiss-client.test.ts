import { describe, expect, it, vi } from "vitest";
import { dismissRun } from "@/lib/dismiss-client";

const respond = (status: number) =>
  vi.fn(async () => new Response(null, { status }));

describe("dismissRun", () => {
  it("sends DELETE for the correlation ID and succeeds on 204", async () => {
    const fetchImpl = respond(204);

    const result = await dismissRun("http://localhost", 8287, "sim-1", fetchImpl);

    expect(result).toEqual({ ok: true });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8287/status/runs/sim-1",
      { method: "DELETE" },
    );
  });

  it("reports a conflict when the run is still active", async () => {
    const result = await dismissRun("http://localhost", 8287, "sim-1", respond(409));

    expect(result).toEqual({
      ok: false,
      message: "Cannot dismiss a run that is still active.",
    });
  });

  it("reports an unreachable process", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("network down");
    });

    const result = await dismissRun("http://localhost", 8287, "sim-1", fetchImpl);

    expect(result.ok).toBe(false);
  });
});
