import { describe, expect, it } from "vitest";
import {
  defaultText,
  moveYear,
  optionsFor,
  textFromYears,
  yearsFromText,
} from "@/lib/form-values";

describe("optionsFor", () => {
  const base = { name: "shuffle", alias: "shuffle", required: false, default: false, choices: null };

  it("offers true and false for boolean fields", () => {
    expect(optionsFor({ ...base, type: "boolean" })).toEqual(["true", "false"]);
  });

  it("uses the backend choices when present", () => {
    expect(optionsFor({ ...base, type: "string", choices: ["A", "B"] })).toEqual(["A", "B"]);
  });

  it("returns null for free-form fields", () => {
    expect(optionsFor({ ...base, type: "string" })).toBeNull();
  });
});

describe("defaultText", () => {
  it("renders blank for null and undefined", () => {
    expect(defaultText(null)).toBe("");
    expect(defaultText(undefined)).toBe("");
  });

  it("renders numbers and booleans as text", () => {
    expect(defaultText(500)).toBe("500");
    expect(defaultText(0.01)).toBe("0.01");
    expect(defaultText(true)).toBe("true");
  });

  it("joins arrays with commas", () => {
    expect(defaultText([2019, 2020])).toBe("2019,2020");
  });

  it("passes strings through", () => {
    expect(defaultText("HOUR_GLASS")).toBe("HOUR_GLASS");
  });
});

describe("year list text", () => {
  it("parses comma text into years", () => {
    expect(yearsFromText("2020, 2019 ,")).toEqual([2019, 2020]);
    expect(yearsFromText("")).toEqual([]);
  });

  it("writes years sorted ascending", () => {
    expect(textFromYears([2021, 2019])).toBe("2019,2021");
    expect(textFromYears([])).toBe("");
  });
});

describe("moveYear", () => {
  it("adds a checked year to the selected list", () => {
    expect(moveYear("2019", "", 2020, true)).toEqual({
      selected: "2019,2020",
      other: "",
    });
  });

  it("removes a year from the other list when it is checked here", () => {
    expect(moveYear("2019", "2020,2021", 2020, true)).toEqual({
      selected: "2019,2020",
      other: "2021",
    });
  });

  it("removes an unchecked year from the selected list only", () => {
    expect(moveYear("2019,2020", "2021", 2019, false)).toEqual({
      selected: "2020",
      other: "2021",
    });
  });
});
