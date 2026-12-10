import { describe, expect, it } from "vitest";
import { buildRequestBody } from "@/lib/request-builder";
import type { FieldMeta } from "@/lib/metadata-client";

function meta(
  name: string,
  alias: string,
  type: string,
  required = false,
): FieldMeta {
  return { name, alias, type, required, default: null, choices: null };
}

const fields: FieldMeta[] = [
  meta("years_to_train", "yearsToTrainNetwork", "array", true),
  meta("max_epochs", "maxNumberOfTrainingEpochs", "integer"),
  meta("learning_rate", "learningRuleLearningRate", "number"),
  meta("shuffle", "shuffle", "boolean"),
  meta("network_structure_algorithm", "networkStructureAlgorithm", "string", true),
];

describe("buildRequestBody", () => {
  it("keys the body by alias and converts values by field type", () => {
    const result = buildRequestBody(fields, {
      years_to_train: "2019, 2020",
      max_epochs: "500",
      learning_rate: "0.01",
      shuffle: "true",
      network_structure_algorithm: "HOUR_GLASS",
    });

    expect(result).toEqual({
      ok: true,
      body: {
        yearsToTrainNetwork: ["2019", "2020"],
        maxNumberOfTrainingEpochs: 500,
        learningRuleLearningRate: 0.01,
        shuffle: true,
        networkStructureAlgorithm: "HOUR_GLASS",
      },
    });
  });

  it("omits optional fields that are blank", () => {
    const result = buildRequestBody(fields, {
      years_to_train: "2020",
      max_epochs: "",
      learning_rate: "   ",
      shuffle: "false",
      network_structure_algorithm: "TAPERED_TREE",
    });

    expect(result).toEqual({
      ok: true,
      body: {
        yearsToTrainNetwork: ["2020"],
        shuffle: false,
        networkStructureAlgorithm: "TAPERED_TREE",
      },
    });
  });

  it("reports every missing required field before anything is sent", () => {
    const result = buildRequestBody(fields, {
      years_to_train: "",
      network_structure_algorithm: " ",
    });

    expect(result).toEqual({
      ok: false,
      errors: [
        "yearsToTrainNetwork is required.",
        "networkStructureAlgorithm is required.",
      ],
    });
  });

  it("reports invalid integer and number values", () => {
    const result = buildRequestBody(fields, {
      years_to_train: "2020",
      max_epochs: "1.5",
      learning_rate: "fast",
      network_structure_algorithm: "X",
    });

    expect(result).toEqual({
      ok: false,
      errors: [
        "maxNumberOfTrainingEpochs must be an integer.",
        "learningRuleLearningRate must be a number.",
      ],
    });
  });

  it("treats an empty array list as missing when the field is required", () => {
    const result = buildRequestBody(fields, {
      years_to_train: " , ",
      network_structure_algorithm: "X",
    });

    expect(result).toEqual({
      ok: false,
      errors: ["yearsToTrainNetwork is required."],
    });
  });
});
