import type { FieldMeta } from "@/lib/metadata-client";

export function optionsFor(field: FieldMeta): string[] | null {
  if (field.choices) return field.choices;
  if (field.type === "boolean") return ["true", "false"];
  return null;
}

export function defaultText(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (Array.isArray(value)) return value.join(",");
  return String(value);
}

export function yearsFromText(text: string): number[] {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter((s) => s.length > 0)
    .map(Number)
    .sort((a, b) => a - b);
}

export function textFromYears(years: number[]): string {
  return [...years].sort((a, b) => a - b).join(",");
}

export function moveYear(
  selected: string,
  other: string,
  year: number,
  checked: boolean,
): { selected: string; other: string } {
  const selectedYears = yearsFromText(selected).filter((y) => y !== year);
  const otherYears = yearsFromText(other).filter((y) => y !== year);
  if (checked) {
    selectedYears.push(year);
    return {
      selected: textFromYears(selectedYears),
      other: textFromYears(otherYears),
    };
  }
  return { selected: textFromYears(selectedYears), other: textFromYears(otherYears) };
}
