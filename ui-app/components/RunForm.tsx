"use client";

import { useEffect, useState, type FormEvent } from "react";
import { fetchNetworksMetadata, type FieldMeta } from "@/lib/metadata-client";
import { fetchTrainingYears } from "@/lib/training-years-client";
import { fetchTournamentYears } from "@/lib/tournament-years-client";
import { defaultText, moveYear, optionsFor, yearsFromText } from "@/lib/form-values";
import { fieldsForRunType } from "@/lib/run-types";
import { buildRequestBody } from "@/lib/request-builder";
import { startRun, type RunResult } from "@/lib/run-client";
import {
  ALL_SEASONS,
  defaultSeasonTypeFor,
  downloadYearOptions,
  seasonTypesFor,
  startDownload,
} from "@/lib/download-client";
import type { FetchLike, RunType } from "@/lib/types";

const RUN_TYPES: { value: RunType; label: string }[] = [
  { value: "SINGLE_TRAINING", label: "Single training" },
  { value: "BATCH_TRAINING", label: "Batch training" },
  { value: "SIMULATION", label: "Simulation" },
  { value: "DOWNLOAD", label: "Download" },
];

const YEAR_FIELDS = new Set(["years_to_train", "years_to_evaluate"]);
const OTHER_YEAR_FIELD: Record<string, string> = {
  years_to_train: "years_to_evaluate",
  years_to_evaluate: "years_to_train",
};

interface RunFormProps {
  baseUrl: string;
  port: number;
  sports: string[];
  busy: boolean;
  fetchImpl?: FetchLike;
}

type Loaded =
  | { key: string; fields: FieldMeta[]; years: number[]; tournamentYears: number[] }
  | { key: string; error: string };

export function RunForm({ baseUrl, port, sports, busy, fetchImpl }: RunFormProps) {
  const [sport, setSport] = useState(sports[0] ?? "");
  const [runType, setRunType] = useState<RunType>("SINGLE_TRAINING");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<string[]>([]);
  const [result, setResult] = useState<RunResult | null>(null);
  const [pending, setPending] = useState(false);
  const [downloadYears, setDownloadYears] = useState<string[]>([]);
  const [downloadSeasonTypes, setDownloadSeasonTypes] = useState<string[]>([
    defaultSeasonTypeFor(sports[0] ?? ""),
  ]);
  const [downloadMessage, setDownloadMessage] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const isDownload = runType === "DOWNLOAD";

  const key = `${port}/${sport}`;

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchNetworksMetadata(baseUrl, port, sport, fetchImpl),
      fetchTrainingYears(baseUrl, port, sport, fetchImpl),
      fetchTournamentYears(baseUrl, port, sport, fetchImpl),
    ])
      .then(([fields, years, tournamentYears]) => {
        if (active) setLoaded({ key, fields, years, tournamentYears });
      })
      .catch((error: unknown) => {
        if (active) {
          setLoaded({
            key,
            error: error instanceof Error ? error.message : String(error),
          });
        }
      });
    return () => {
      active = false;
    };
  }, [baseUrl, port, sport, key, fetchImpl]);

  const current = loaded?.key === key ? loaded : null;
  const allFields = current && "fields" in current ? current.fields : [];
  const years = current && "years" in current ? current.years : [];
  const tournamentYears = current && "tournamentYears" in current ? current.tournamentYears : [];
  const visible = fieldsForRunType(allFields, runType);

  function choicesFor(field: FieldMeta): string[] | null {
    if (field.name === "tournament_year") {
      return [...tournamentYears].sort((a, b) => b - a).map(String);
    }
    return optionsFor(field);
  }

  function valueOf(field: FieldMeta): string {
    return field.name in edits ? edits[field.name] : defaultText(field.default);
  }

  function setValue(name: string, value: string) {
    setEdits((prev) => ({ ...prev, [name]: value }));
  }

  function toggleYear(name: string, year: number, checked: boolean) {
    const other = OTHER_YEAR_FIELD[name];
    const values = {
      selected: valueOf(visibleField(name)),
      other: valueOf(visibleField(other)),
    };
    const moved = moveYear(values.selected, values.other, year, checked);
    setEdits((prev) => ({ ...prev, [name]: moved.selected, [other]: moved.other }));
  }

  function visibleField(name: string): FieldMeta {
    const field = allFields.find((f) => f.name === name);
    return field ?? { name, alias: name, type: "string", required: false, default: null, choices: null };
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isDownload) {
      await submitDownload();
      return;
    }
    const values: Record<string, string> = {};
    for (const field of visible) values[field.name] = valueOf(field);
    const built = buildRequestBody(visible, values);
    if (!built.ok) {
      setErrors(built.errors);
      setResult(null);
      return;
    }
    setErrors([]);
    setPending(true);
    const outcome = await startRun({
      baseUrl,
      port,
      sport,
      runType: runType as Exclude<RunType, "DOWNLOAD">,
      body: built.body,
      fetchImpl,
    });
    setResult(outcome);
    setPending(false);
  }

  async function submitDownload() {
    if (downloadYears.length === 0) {
      setDownloadError("Select at least one year or ALL.");
      setDownloadMessage(null);
      return;
    }
    if (downloadSeasonTypes.length === 0) {
      setDownloadError("Select at least one season type.");
      setDownloadMessage(null);
      return;
    }
    setDownloadError(null);
    setPending(true);
    const outcome = await startDownload(
      baseUrl,
      port,
      sport,
      downloadYears,
      downloadSeasonTypes,
      fetchImpl,
    );
    setPending(false);
    if (outcome.ok) {
      setDownloadMessage(`Download started (job ${outcome.jobId}).`);
    } else {
      setDownloadError(outcome.message);
      setDownloadMessage(null);
    }
  }

  function toggleDownloadSeasonType(value: string, checked: boolean) {
    setDownloadSeasonTypes((prev) => {
      const without = prev.filter((t) => t !== value);
      return checked ? [...without, value] : without;
    });
  }

  function toggleDownloadYear(value: string, checked: boolean) {
    setDownloadYears((prev) => {
      const without = prev.filter((y) => y !== value);
      if (!checked) return without;
      return value === ALL_SEASONS ? [ALL_SEASONS] : [...without.filter((y) => y !== ALL_SEASONS), value];
    });
  }

  const currentYear = new Date().getFullYear();

  return (
    <section>
      <h2>Start a run</h2>
      <form onSubmit={onSubmit}>
        <div className="controls">
        <label>
          <span className="pill-label">Sport</span>{" "}
          <select
            value={sport}
            onChange={(e) => {
              setSport(e.target.value);
              setDownloadSeasonTypes([defaultSeasonTypeFor(e.target.value)]);
            }}
          >

            {sports.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="pill-label">Run type</span>{" "}
          <select
            value={runType}
            onChange={(e) => setRunType(e.target.value as RunType)}
          >
            {RUN_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>
        </label>
        </div>

        {!isDownload && current && "error" in current && <p role="alert">{current.error}</p>}
        {!isDownload && !current && <p>Loading fields…</p>}

        {isDownload && (
          <fieldset>
            <legend>Season type (required)</legend>
            <div className="year-options">
              {seasonTypesFor(sport).map((type) => (
                <label key={type.value}>
                  <input
                    type="checkbox"
                    value={type.value}
                    checked={downloadSeasonTypes.includes(type.value)}
                    onChange={(e) => toggleDownloadSeasonType(type.value, e.target.checked)}
                  />
                  {type.label}
                </label>
              ))}
            </div>
          </fieldset>
        )}

        {isDownload && (
          <fieldset>
            <legend>Seasons (required)</legend>
            <div className="year-options">
              <label>
                <input
                  type="checkbox"
                  value={ALL_SEASONS}
                  checked={downloadYears.includes(ALL_SEASONS)}
                  onChange={(e) => toggleDownloadYear(ALL_SEASONS, e.target.checked)}
                />
                ALL
              </label>
              {downloadYearOptions(currentYear).map((year) => (
                <label key={year}>
                  <input
                    type="checkbox"
                    value={year}
                    checked={downloadYears.includes(String(year))}
                    onChange={(e) => toggleDownloadYear(String(year), e.target.checked)}
                  />
                  {year}
                </label>
              ))}
            </div>
          </fieldset>
        )}

        {!isDownload && current && "fields" in current && (
          <fieldset>
            {visible.map((field) => {
              if (YEAR_FIELDS.has(field.name)) {
                const selected = yearsFromText(valueOf(field));
                return (
                  <fieldset key={field.name}>
                    <legend>
                      {field.alias}
                      {field.required && <span> (required)</span>}
                    </legend>
                    <div className="year-options">
                    {years.map((year) => (
                      <label key={year}>
                        <input
                          type="checkbox"
                          value={year}
                          checked={selected.includes(year)}
                          onChange={(e) =>
                            toggleYear(field.name, year, e.target.checked)
                          }
                        />
                        {year}
                      </label>
                    ))}
                    </div>
                  </fieldset>
                );
              }

              const inputId = `field-${key}-${field.name}`;
              return (
                <div key={field.name} className="field-row">
                  <label htmlFor={inputId}>
                    {field.alias}
                    {field.required && <span> (required)</span>}
                  </label>
                  {choicesFor(field) ? (
                    <select
                      id={inputId}
                      value={valueOf(field)}
                      onChange={(e) => setValue(field.name, e.target.value)}
                    >
                      {!field.required && <option value="">(not set)</option>}
                      {field.required && <option value="">(choose one)</option>}
                      {choicesFor(field)?.map((choice) => (
                        <option key={choice} value={choice}>
                          {choice}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      id={inputId}
                      type="text"
                      value={valueOf(field)}
                      onChange={(e) => setValue(field.name, e.target.value)}
                    />
                  )}
                </div>
              );
            })}
          </fieldset>
        )}

        <button
          type="submit"
          disabled={
            pending ||
            busy ||
            (!isDownload && (!current || !("fields" in current)))
          }
        >
          Start run
        </button>
      </form>

      {isDownload && downloadError && <p role="alert">{downloadError}</p>}
      {isDownload && downloadMessage && <p>{downloadMessage}</p>}

      {errors.length > 0 && (
        <ul role="alert">
          {errors.map((message) => (
            <li key={message}>{message}</li>
          ))}
        </ul>
      )}

      {result?.ok && (
        <div>
          <p>Run started (HTTP {result.status}).</p>
        </div>
      )}

      {result && !result.ok && (
        <div role="alert">
          <p>
            {result.message}
            {result.code ? ` (${result.code})` : ""}
          </p>
          {result.correlationId && <p>Correlation ID: {result.correlationId}</p>}
          {result.details.length > 0 && (
            <ul>
              {result.details.map((detail) => (
                <li key={detail}>{detail}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
