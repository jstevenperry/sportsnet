import { describe, expect, it } from "vitest";
import { fieldsForRunType } from "@/lib/run-types";
import type { FieldMeta } from "@/lib/metadata-client";

function field(name: string): FieldMeta {
  return { name, alias: name, type: "string", required: false, default: null, choices: null };
}

const allFields = [
  field("years_to_train"),
  field("max_epochs"),
  field("number_of_batch_iterations"),
  field("network_ids"),
  field("tournament_year"),
];

describe("fieldsForRunType", () => {
  it("offers only training fields for single training", () => {
    expect(
      fieldsForRunType(allFields, "SINGLE_TRAINING").map((f) => f.name),
    ).toEqual(["years_to_train", "max_epochs"]);
  });

  it("offers training fields plus batch iterations for batch training", () => {
    expect(
      fieldsForRunType(allFields, "BATCH_TRAINING").map((f) => f.name),
    ).toEqual(["years_to_train", "max_epochs", "number_of_batch_iterations"]);
  });

  it("offers only simulation fields for simulation", () => {
    expect(
      fieldsForRunType(allFields, "SIMULATION").map((f) => f.name),
    ).toEqual(["network_ids", "tournament_year"]);
  });
});
