import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/image", () => ({
  default: ({
    priority,
    alt = "",
    ...props
  }: React.ImgHTMLAttributes<HTMLImageElement> & { priority?: boolean }) => {
    void priority;
    // eslint-disable-next-line @next/next/no-img-element
    return <img alt={alt} {...props} />;
  },
}));

vi.mock("@/components/ProcessList", () => ({
  ProcessList: () => <div>Process list</div>,
}));

vi.mock("@/components/RunForm", () => ({
  RunForm: () => <div>Run form</div>,
}));

vi.mock("@/components/PredictionsView", () => ({
  PredictionsView: () => <div>Predictions view</div>,
}));

vi.mock("@/components/AnalyticsView", () => ({
  AnalyticsView: () => <div>Analytics view</div>,
}));

vi.mock("@/components/RunTable", () => ({
  RunTable: () => <div>Run table</div>,
}));

vi.mock("@/lib/scanner", () => ({
  scanPorts: vi.fn(),
  startPolling: vi.fn(() => () => {}),
}));

import Home from "./page";

describe("Home sidebar", () => {
  it("places START RUN below Analytics", () => {
    render(<Home />);

    const aside = screen.getByRole("complementary");
    const startRun = screen.getByRole("button", { name: "START RUN" });
    const analyticsHeading = screen.getByRole("heading", { name: "Analytics" });

    expect(aside.contains(startRun)).toBe(true);
    const children = Array.from(aside.children);
    expect(children.indexOf(startRun)).toBeGreaterThan(
      children.indexOf(analyticsHeading),
    );
  });

  it("places the process list between Analytics and START RUN", () => {
    render(<Home />);

    const analytics = screen.getByRole("heading", { name: "Analytics" });
    const processes = screen.getByRole("heading", { name: "Processes" });
    const processList = screen.getByText("Process list");
    const startRun = screen.getByRole("button", { name: "START RUN" });

    expect(analytics.nextElementSibling?.nextElementSibling).toBe(processes);
    expect(processes.nextElementSibling).toBe(processList);
    expect(processList.nextElementSibling).toBe(startRun);
  });
});
