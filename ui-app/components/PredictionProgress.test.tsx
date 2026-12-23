import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { PredictionProgress } from "@/components/PredictionProgress";

vi.mock("@/lib/status-client", () => ({
  probePort: vi.fn().mockResolvedValue(null),
}));

describe("PredictionProgress", () => {
  it("shows the port of the process running the simulation", () => {
    const { rerender } = render(
      <PredictionProgress port={8287} sport="nfl" tournamentYear={2026} startedAt={Date.now()} />,
    );

    expect(screen.getByText("SportsNeurd process: 8287")).toBeTruthy();

    rerender(
      <PredictionProgress port={8290} sport="nfl" tournamentYear={2026} startedAt={Date.now()} />,
    );
    expect(screen.getByText("SportsNeurd process: 8290")).toBeTruthy();
  });
});
