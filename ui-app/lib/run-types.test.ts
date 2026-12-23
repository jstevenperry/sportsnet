import { describe, expect, it } from "vitest";
import { fieldsForRunType, markRequiredFields } from "@/lib/run-types";
import type { FieldMeta } from "@/lib/metadata-client";

function field(name: string): FieldMeta {
  return { name, alias: name, type: "string", required: false, default: null, choices: null };
}

const allFields = [
  field("years_to_train"),
  field("max_epochs"),
  field("number_of_batch_iterations"),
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
    ).toEqual(["tournament_year"]);
  });
});

describe("markRequiredFields", () => {
  it("marks hidden layers, performance threshold, and batch iterations required even when they have defaults", () => {
    const fields = [
      { ...field("number_of_hidden_layers"), default: 11 },
      { ...field("network_performance_threshold"), default: 51 },
      field("number_of_batch_iterations"),
      { ...field("max_epochs"), default: 500 },
    ];
    expect(markRequiredFields(fields).map((f) => [f.name, f.required])).toEqual([
      ["number_of_hidden_layers", true],
      ["network_performance_threshold", true],
      ["number_of_batch_iterations", true],
      ["max_epochs", false],
    ]);
  });
});
