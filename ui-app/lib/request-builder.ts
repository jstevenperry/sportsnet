import type { FieldMeta } from "@/lib/metadata-client";

export type BuildResult =
  | { ok: true; body: Record<string, unknown> }
  | { ok: false; errors: string[] };

const LIST_TYPES = new Set(["array"]);

function convert(
  field: FieldMeta,
  raw: string,
): { value: unknown } | { error: string } {
  if (LIST_TYPES.has(field.type)) {
    const items = raw
      .split(",")
      .map((s) => s.trim())
      .filter((s) => s.length > 0);
    return items.length === 0
      ? { error: `${field.alias} is required.` }
      : { value: items };
  }
  if (field.type === "integer") {
    return /^-?\d+$/.test(raw)
      ? { value: Number(raw) }
      : { error: `${field.alias} must be an integer.` };
  }
  if (field.type === "number") {
    const n = Number(raw);
    return raw.length > 0 && Number.isFinite(n)
      ? { value: n }
      : { error: `${field.alias} must be a number.` };
  }
  if (field.type === "boolean") {
    if (raw === "true") return { value: true };
    if (raw === "false") return { value: false };
    return { error: `${field.alias} must be true or false.` };
  }
  return { value: raw };
}

export function buildRequestBody(
  fields: FieldMeta[],
  values: Record<string, string | undefined>,
): BuildResult {
  const body: Record<string, unknown> = {};
  const errors: string[] = [];

  for (const field of fields) {
    const raw = (values[field.name] ?? "").trim();

    if (raw.length === 0) {
      if (field.required) errors.push(`${field.alias} is required.`);
      continue;
    }

    const result = convert(field, raw);
    if ("error" in result) {
      errors.push(result.error);
    } else {
      body[field.alias] = result.value;
    }
  }

  return errors.length > 0 ? { ok: false, errors } : { ok: true, body };
}
