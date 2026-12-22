import { fetchSchedule } from "@/lib/predictions-client";
import { type PredictionSchedule } from "@/lib/predictions";
import { parseRankingCsv, type ParsedRanking } from "@/lib/ranking-table";
import { findFreeSportsneurdPort, type ScanOptions } from "@/lib/scanner";
import { startRun, type RunResult } from "@/lib/run-client";

// Run state lives outside React so a run keeps going, and keeps its result, when its view unmounts.
export type RunPhase = "idle" | "loading" | "simulating" | "ready" | "error";

export const NO_FREE_PROCESS_MESSAGE = "NO FREE PROCESS TRY AGAIN LATER";

export interface RunState {
  phase: RunPhase;
  error: string | null;
  lookbackInput: string;
  port: number | null;
  startedAt: number | null;
  schedule: PredictionSchedule | null;
  ranking: ParsedRanking | null;
  networksUsed: number | null;
  elapsedMillis: number | null;
}

export interface PredictionApi {
  findFreeSportsneurdPort: (scan: Omit<ScanOptions, "fetchImpl">, reserved: Set<number>) => Promise<number | null>;
  fetchSchedule: typeof fetchSchedule;
  startRun: typeof startRun;
  parseRankingCsv: typeof parseRankingCsv;
}

export interface PredictionRunInput {
  lookbackInput: string;
  scan: Omit<ScanOptions, "fetchImpl">;
}

const IDLE: RunState = {
  phase: "idle",
  error: null,
  lookbackInput: "7",
  port: null,
  startedAt: null,
  schedule: null,
  ranking: null,
  networksUsed: null,
  elapsedMillis: null,
};
const defaultApi: PredictionApi = { findFreeSportsneurdPort, fetchSchedule, startRun, parseRankingCsv };
const states = new Map<string, RunState>();
const listeners = new Set<() => void>();
// Ports claimed by in-progress runs. A run's process only shows RUNNING on the server after its simulation starts, so this covers the gap.
const reservedPorts = new Set<number>();

export function getRunState(sport: string): RunState {
  return states.get(sport) ?? IDLE;
}

export function subscribeToRuns(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function clearPredictionRuns(): void {
  states.clear();
}

function update(sport: string, patch: Partial<RunState>): void {
  states.set(sport, { ...getRunState(sport), ...patch });
  listeners.forEach((listener) => listener());
}

// Starts a run for one sport on the lowest free SportsNeurd process. A second start while a run is in progress is ignored.
export async function runPrediction(
  sport: string,
  input: PredictionRunInput,
  api: PredictionApi = defaultApi,
): Promise<void> {
  const current = getRunState(sport);
  if (current.phase === "loading" || current.phase === "simulating") return;

  update(sport, {
    phase: "loading",
    error: null,
    port: null,
    ranking: null,
    networksUsed: null,
    elapsedMillis: null,
    lookbackInput: input.lookbackInput,
    startedAt: Date.now(),
  });
  let port: number | null = null;
  try {
    port = await api.findFreeSportsneurdPort(input.scan, reservedPorts);
    if (port === null) {
      update(sport, { phase: "error", error: NO_FREE_PROCESS_MESSAGE });
      return;
    }
    update(sport, { port });
    const loaded = await api.fetchSchedule({
      baseUrl: input.scan.baseUrl,
      port,
      sport,
      lookbackDays: Number(input.lookbackInput),
    });
    update(sport, { schedule: loaded, phase: "simulating" });
    const result: RunResult = await api.startRun({
      baseUrl: input.scan.baseUrl,
      port,
      sport,
      runType: "SIMULATION",
      body: { tournamentYear: loaded.tournamentYear },
    });
    if (!result.ok) {
      update(sport, { phase: "error", error: result.message });
      return;
    }
    const parsed = api.parseRankingCsv(result.text);
    if (!parsed) {
      update(sport, { phase: "error", error: "The simulation did not return a ranking." });
      return;
    }
    update(sport, {
      ranking: parsed,
      networksUsed: result.networksUsed ?? null,
      elapsedMillis: Date.now() - (getRunState(sport).startedAt ?? Date.now()),
      phase: "ready",
    });
  } catch (caught) {
    update(sport, { phase: "error", error: caught instanceof Error ? caught.message : "Prediction failed." });
  } finally {
    if (port !== null) reservedPorts.delete(port);
  }
}
