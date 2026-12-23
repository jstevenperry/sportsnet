import { describe, expect, it } from "vitest";
import { findIdlePort } from "@/lib/idle-port";
import type { Responder, RunStatus } from "@/lib/types";

const run = (state: RunStatus["state"]): RunStatus =>
  ({ state } as unknown as RunStatus);

const sportsneurd = (port: number, states: RunStatus["state"][]): Responder =>
  ({
    kind: "sportsneurd",
    port,
    status: { runs: states.map(run) },
  }) as unknown as Responder;

describe("findIdlePort", () => {
  it("returns the lowest port of a SportsNeurd process with no running run", () => {
    const responders: Responder[] = [
      sportsneurd(8290, ["IDLE"]),
      sportsneurd(8288, ["RUNNING"]),
      sportsneurd(8289, []),
    ];
    expect(findIdlePort(responders)).toBe(8289);
  });

  it("ignores unknown responders", () => {
    const responders: Responder[] = [{ kind: "unknown", port: 8285 }];
    expect(findIdlePort(responders)).toBeNull();
  });

  it("returns null when every SportsNeurd process is busy", () => {
    const responders: Responder[] = [sportsneurd(8287, ["RUNNING"])];
    expect(findIdlePort(responders)).toBeNull();
  });
});
