import { describe, expect, it } from "vitest";
import { fetchTrainingYears } from "@/lib/training-years-client";

describe("fetchTrainingYears", () => {
  it("shows the backend message when the request fails", async () => {
    const fetchImpl = async () =>
      new Response(
        JSON.stringify({
          code: "validation_error",
          message: "/data/2003/Playoff-Participant-ALL.csv for year 2003: expected header team_name,number_of_victories",
        }),
        { status: 400, headers: { "Content-Type": "application/json" } },
      );
    await expect(fetchTrainingYears("http://x", 8287, "nba", fetchImpl)).rejects.toThrow(
      "expected header team_name,number_of_victories",
    );
  });

  it("falls back to the status when the error body has no message", async () => {
    const fetchImpl = async () => new Response("oops", { status: 500 });
    await expect(fetchTrainingYears("http://x", 8287, "nba", fetchImpl)).rejects.toThrow(
      "Training years request failed with status 500.",
    );
  });
});
