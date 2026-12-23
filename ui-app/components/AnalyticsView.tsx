"use client";

import { useEffect, useState } from "react";
import { TrainingYearHistogram } from "@/components/TrainingYearHistogram";
import { RefreshIntervalSelect } from "@/components/RefreshIntervalSelect";
import { config } from "@/lib/config";
import {
  fetchNetworkSummary,
  pickSportsneurdPort,
  type NetworkSummary,
} from "@/lib/analytics-client";
import type { Responder } from "@/lib/types";

interface AnalyticsViewProps {
  sport: string;
  baseUrl?: string;
  responders: Responder[];
  refreshIntervalMs: number;
  onRefreshIntervalChange: (ms: number) => void;
}

export function AnalyticsView({
  sport,
  baseUrl = config.baseUrl,
  responders,
  refreshIntervalMs,
  onRefreshIntervalChange,
}: AnalyticsViewProps) {
  const port = pickSportsneurdPort(responders);
  const requestKey = port === null ? null : `${baseUrl}:${port}/${sport}`;
  const [result, setResult] = useState<{
    key: string;
    summary?: NetworkSummary;
    error?: string;
  } | null>(null);
  const current = result?.key === requestKey ? result : null;
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    if (port === null || requestKey === null) return;
    let ignore = false;
    const load = (background: boolean) => {
      if (background) setRefreshing(true);
      fetchNetworkSummary({ baseUrl, port, sport })
        .then((summary) => {
          if (!ignore) setResult({ key: requestKey, summary });
        })
        .catch((caught: unknown) => {
          if (!ignore) {
            setResult({
              key: requestKey,
              error: caught instanceof Error ? caught.message : String(caught),
            });
          }
        })
        .finally(() => setRefreshing(false));
    };
    load(false);
    const timer = refreshIntervalMs
      ? setInterval(() => load(true), refreshIntervalMs)
      : undefined;
    return () => {
      ignore = true;
      if (timer !== undefined) clearInterval(timer);
    };
  }, [baseUrl, port, sport, requestKey, refreshIntervalMs]);

  const summary = current?.summary;
  const error = current?.error;

  return (
    <section className="analytics">
      <h2>
        <span>
          <span className="pill-label">Analytics:</span> {sport.toUpperCase()}
        </span>
        {refreshing && (
          <span className="refreshing-indicator">
            <span
              className="spinner"
              role="img"
              aria-label="Refreshing network summary"
            />
            <span>Refreshing...</span>
          </span>
        )}
        {summary && (
          <span className="analytics-total">
            <span className="pill-label">Total networks</span> <strong>{summary.totalNetworks}</strong>
          </span>
        )}
      </h2>
      <RefreshIntervalSelect value={refreshIntervalMs} onChange={onRefreshIntervalChange} />
      {port === null && <p>No SportsNeurd process is running.</p>}
      {port !== null && !summary && !error && (
        <div className="loading-overlay" role="status">
          <span className="spinner spinner-large" aria-hidden="true" />
          <p>Loading network summary...</p>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {summary && (
        <>
          <h3>
            <span className="pill-label">Networks by training year</span>
          </h3>
          <TrainingYearHistogram rows={summary.networksByTrainingYear} />
          <h3>
            <span className="pill-label">Networks by evaluation year</span>
          </h3>
          <TrainingYearHistogram
            title="Networks by evaluation year"
            rows={summary.networksByEvaluationYear}
          />
        </>
      )}
    </section>
  );
}
