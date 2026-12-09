import type { FieldMeta } from "@/lib/metadata-client";
import type { RunType } from "@/lib/types";

const SIMULATION_FIELDS = new Set(["network_ids", "tournament_year"]);
const BATCH_ONLY_FIELDS = new Set(["number_of_batch_iterations"]);

export function fieldsForRunType(
  fields: FieldMeta[],
  runType: RunType,
): FieldMeta[] {
  if (runType === "SIMULATION") {
    return fields.filter((f) => SIMULATION_FIELDS.has(f.name));
  }
  return fields.filter((f) => {
    if (SIMULATION_FIELDS.has(f.name)) return false;
    if (BATCH_ONLY_FIELDS.has(f.name)) return runType === "BATCH_TRAINING";
    return true;
  });
}
