import { useState } from "react";
import { startRun, type RunResult } from "@/lib/run-client";
import type { FetchLike, RunStatus } from "@/lib/types";

interface RunTableProps {
  runs: RunStatus[];
  baseUrl?: string;
  port?: number;
  fetchImpl?: FetchLike;
}

export function RunTable({ runs, baseUrl, port, fetchImpl }: RunTableProps) {
  if (runs.length === 0) {
    return <p>No runs on this process.</p>;
  }
  const busy = runs.some((run) => run.state === "RUNNING");
  return (
    <div className="run-list">
      {runs.map((run, index) => (
        <dl key={`${run.correlationId ?? "run"}-${index}`} className="run">
          <div>
            <dt>Run type</dt>
            <dd>{run.runType ?? "—"}</dd>
          </div>
          <div>
            <dt>State</dt>
            <dd>
              <span className={`badge badge-${run.state.toLowerCase()}`}>
                {run.state}
              </span>
            </dd>
          </div>
          <div>
            <dt>Sport</dt>
            <dd>{run.sport ?? "—"}</dd>
          </div>
          <div>
            <dt>Correlation ID</dt>
            <dd className="id-cell">{run.correlationId ?? "—"}</dd>
          </div>
          <div>
            <dt>Activity</dt>
            <dd>{run.activity ?? "—"}</dd>
          </div>
          <div>
            <dt>Progress</dt>
            <dd>
              {run.progress ? (
                <>
                  <progress
                    value={run.progress.percent}
                    max={100}
                    role="progressbar"
                    aria-valuenow={run.progress.percent}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-label="Run progress"
                  />{" "}
                  {run.progress.current} / {run.progress.total}
                </>
              ) : (
                "Unknown total"
              )}
            </dd>
          </div>
          <div>
            <dt>Outcome</dt>
            <dd>
              {run.outcome ? (
                <span className={`badge badge-${run.outcome.toLowerCase()}`}>
                  {run.outcome}
                </span>
              ) : (
                "—"
              )}
            </dd>
          </div>
          {run.savedNetworks !== null && (
            <div>
              <dt>Saved networks</dt>
              <dd>{run.savedNetworks}</dd>
            </div>
          )}
          {run.runType === "BATCH_TRAINING" &&
            run.requestBody !== null &&
            run.sport !== null &&
            port !== undefined &&
            baseUrl !== undefined && (
              <RunAgainButton
                baseUrl={baseUrl}
                port={port}
                sport={run.sport}
                body={run.requestBody}
                disabled={busy}
                fetchImpl={fetchImpl}
              />
            )}
        </dl>
      ))}
    </div>
  );
}

interface RunAgainButtonProps {
  baseUrl: string;
  port: number;
  sport: string;
  body: Record<string, unknown>;
  disabled: boolean;
  fetchImpl?: FetchLike;
}

function RunAgainButton({
  baseUrl,
  port,
  sport,
  body,
  disabled,
  fetchImpl,
}: RunAgainButtonProps) {
  const [result, setResult] = useState<RunResult | null>(null);
  const [pending, setPending] = useState(false);

  async function onClick() {
    setPending(true);
    const outcome = await startRun({
      baseUrl,
      port,
      sport,
      runType: "BATCH_TRAINING",
      body,
      fetchImpl,
    });
    setResult(outcome);
    setPending(false);
  }

  return (
    <div className="run-again">
      <button type="button" onClick={onClick} disabled={disabled || pending}>
        Run again
      </button>
      {result?.ok && <p>Batch started (HTTP {result.status}).</p>}
      {result && !result.ok && <p role="alert">{result.message}</p>}
    </div>
  );
}
