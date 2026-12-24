"use client";

import { useEffect, useState } from "react";
import { config } from "@/lib/config";
import { probePort } from "@/lib/status-client";
import type { RunStatus } from "@/lib/types";

interface PredictionProgressProps {
  port: number;
  sport: string;
  tournamentYear: number;
  startedAt: number;
}

const ELAPSED_TICK_MILLIS = 1000;

function formatDuration(totalSeconds: number): string {
  const total = Math.max(0, Math.round(totalSeconds));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  return [hours, minutes, seconds].map((part) => String(part).padStart(2, "0")).join(":");
}

// Shows that a simulation is running. Polls the process status for progress.
export function PredictionProgress({ port, sport, tournamentYear, startedAt }: PredictionProgressProps) {
  const [run, setRun] = useState<RunStatus | null>(null);
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    let cancelled = false;
    const poll = async () => {
      const responder = await probePort(config.baseUrl, port, config.portTimeoutMs);
      if (cancelled || responder?.kind !== "sportsneurd") return;
      const running = responder.status.runs.find(
        (candidate) => candidate.runType === "SIMULATION" && candidate.state === "RUNNING",
      );
      setRun(running ?? null);
    };
    poll();
    const pollTimer = setInterval(poll, config.pollIntervalMs);
    const clockTimer = setInterval(() => setNow(Date.now()), ELAPSED_TICK_MILLIS);
    return () => {
      cancelled = true;
      clearInterval(pollTimer);
      clearInterval(clockTimer);
    };
  }, [port]);

  const elapsedSeconds = (now - startedAt) / 1000;
  return (
    <div className="progress-card" role="status" aria-live="polite">
      <h3>Simulation running</h3>
      <p>
        {sport.toUpperCase()} tournament simulation for {tournamentYear}. This can take a few
        minutes. <strong>DO NOT CLOSE THIS PAGE.</strong>
      </p>
      <p>SportsNeurd process: {port}</p>
      <p>Elapsed: {formatDuration(elapsedSeconds)}</p>
      {run?.activity && <p>Activity: {run.activity}</p>}
      {run?.progress && (
        <p>
          Progress: {run.progress.current} of {run.progress.total} ({run.progress.percent}%)
        </p>
      )}
      {typeof run?.estimatedRemainingSeconds === "number" && (
        <p>Estimated remaining: {formatDuration(run.estimatedRemainingSeconds)}</p>
      )}
    </div>
  );
}
