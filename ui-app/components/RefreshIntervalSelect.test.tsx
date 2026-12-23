import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { RefreshIntervalSelect } from "@/components/RefreshIntervalSelect";

afterEach(() => {
  cleanup();
});

describe("RefreshIntervalSelect", () => {
  it("offers 10 seconds, then 30 to 120 seconds in 30 second steps", () => {
    render(<RefreshIntervalSelect value={30000} onChange={() => {}} />);

    const options = screen.getAllByRole("option").map((option) => option.textContent);
    expect(options).toEqual([
      "10 seconds",
      "30 seconds",
      "60 seconds",
      "90 seconds",
      "120 seconds",
    ]);
  });

  it("reports the chosen interval in milliseconds", () => {
    const onChange = vi.fn();
    render(<RefreshIntervalSelect value={30000} onChange={onChange} />);

    fireEvent.change(screen.getByLabelText("Refresh interval"), { target: { value: "90000" } });

    expect(onChange).toHaveBeenCalledWith(90000);
  });
});
