import { describe, expect, it } from "vitest";
import { readConfig } from "@/lib/config";

describe("readConfig", () => {
  it("uses documented defaults when no variables are set", () => {
    expect(readConfig({})).toEqual({
      baseUrl: "http://localhost",
      portStart: 8287,
      portEnd: 8400,
      pollIntervalMs: 2000,
      portTimeoutMs: 500,
      sports: ["mlb", "nfl", "ncaabb", "cfb", "nba"],
    });
  });

  it("reads overrides and treats blank values as defaults", () => {
    const config = readConfig({
      baseUrl: "http://192.168.1.5",
      portStart: "9000",
      portEnd: "9010",
      pollIntervalMs: "5000",
      portTimeoutMs: " ",
      sports: "mlb, nfl",
    });

    expect(config.baseUrl).toBe("http://192.168.1.5");
    expect(config.portStart).toBe(9000);
    expect(config.portEnd).toBe(9010);
    expect(config.pollIntervalMs).toBe(5000);
    expect(config.portTimeoutMs).toBe(500);
    expect(config.sports).toEqual(["mlb", "nfl"]);
  });

  it("rejects a port range that is not a valid integer range", () => {
    expect(() => readConfig({ portStart: "abc" })).toThrow(/portStart/);
    expect(() => readConfig({ portStart: "9000", portEnd: "8999" })).toThrow(
      /portEnd/,
    );
    expect(() => readConfig({ portStart: "0" })).toThrow(/portStart/);
  });

  it("rejects non-positive timing values", () => {
    expect(() => readConfig({ pollIntervalMs: "0" })).toThrow(/pollIntervalMs/);
    expect(() => readConfig({ portTimeoutMs: "-1" })).toThrow(/portTimeoutMs/);
  });
});
