import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { TrainingYearHistogram } from "@/components/TrainingYearHistogram";

afterEach(() => {
  cleanup();
});

describe("TrainingYearHistogram", () => {
  it("labels the chart with the title it is given", () => {
    render(<TrainingYearHistogram title="Networks by evaluation year" rows={[{ year: 2024, networkCount: 1 }]} />);

    expect(screen.getByRole("img", { name: "Networks by evaluation year" })).toBeTruthy();
  });

  it("shows zero-count bars for years between the first and last year", () => {
    render(
      <TrainingYearHistogram
        rows={[
          { year: 2020, networkCount: 2 },
          { year: 2022, networkCount: 1 },
        ]}
      />,
    );

    expect(screen.getByLabelText("2021: 0 networks")).toBeTruthy();
    expect(screen.getByLabelText("2020: 2 networks")).toBeTruthy();
  });

  it("shows the year-count axis in round steps", () => {
    const { container } = render(
      <TrainingYearHistogram rows={[{ year: 2020, networkCount: 11 }]} />,
    );

    const ticks = Array.from(container.querySelectorAll(".histogram-axis-y")).map(
      (tick) => tick.textContent,
    );
    expect(ticks).toEqual(["0", "5", "10", "15"]);
  });

  it("shows the exact network count for a year in a popup while hovered", () => {
    render(
      <TrainingYearHistogram
        rows={[
          { year: 2020, networkCount: 2 },
          { year: 2021, networkCount: 1 },
        ]}
      />,
    );

    fireEvent.mouseEnter(screen.getByLabelText("2020: 2 networks"));
    expect(screen.getByRole("tooltip").textContent).toBe("2020: 2 networks");

    fireEvent.mouseLeave(screen.getByLabelText("2020: 2 networks"));
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("uses the singular for one network", () => {
    render(<TrainingYearHistogram rows={[{ year: 2021, networkCount: 1 }]} />);

    fireEvent.focus(screen.getByLabelText("2021: 1 network"));
    expect(screen.getByRole("tooltip").textContent).toBe("2021: 1 network");
  });

  it("shows (none) when there are no networks", () => {
    render(<TrainingYearHistogram rows={[]} />);

    expect(screen.getByText("(none)")).toBeTruthy();
  });
});
