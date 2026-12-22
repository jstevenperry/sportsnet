import { describe, expect, it, vi } from "vitest";
import { requestShutdown } from "@/lib/shutdown-client";

describe("requestShutdown", () => {
  it("posts to the shutdown endpoint and reports success on 202", async () => {
    const fetchImpl = vi.fn(async () => new Response("{}", { status: 202 }));

    const result = await requestShutdown("http://localhost", 8289, fetchImpl);

    expect(result).toEqual({ ok: true });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://localhost:8289/status/shutdown",
      { method: "POST" },
    );
  });

  it("reports that runs are active on 409", async () => {
    const fetchImpl = vi.fn(async () => new Response("{}", { status: 409 }));

    const result = await requestShutdown("http://localhost", 8289, fetchImpl);

    expect(result).toEqual({
      ok: false,
      message: "Cannot shut down while runs are active.",
    });
  });

  it("reports an unreachable process", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("network down");
    });

    const result = await requestShutdown("http://localhost", 8289, fetchImpl);

    expect(result).toEqual({
      ok: false,
      message: "Could not reach SportsNeurd on port 8289.",
    });
  });
});
