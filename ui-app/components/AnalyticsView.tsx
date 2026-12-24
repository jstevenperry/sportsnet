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

interface AnalyticsCacheEntry {
  summary?: NetworkSummary;
  error?: string;
  updatedAt?: number;
  pending?: Promise<AnalyticsCacheEntry>;
}

export type AnalyticsCache = Map<string, AnalyticsCacheEntry>;

interface AnalyticsViewProps {
  sport: string;
  baseUrl?: string;
  responders: Responder[];
  refreshIntervalMs: number;
  onRefreshIntervalChange: (ms: number) => void;
  summaryCache?: AnalyticsCache;
}

export function AnalyticsView({
  sport,
  baseUrl = config.baseUrl,
  responders,
  refreshIntervalMs,
  onRefreshIntervalChange,
  summaryCache,
}: AnalyticsViewProps) {
  const port = pickSportsneurdPort(responders);
  const requestKey = port === null ? null : JSON.stringify([baseUrl, port, sport]);
  const [localCache] = useState<AnalyticsCache>(() => new Map());
  const cache = summaryCache ?? localCache;
  const current = requestKey === null ? null : cache.get(requestKey);
  const [, updateView] = useState(0);

  useEffect(() => {
    if (port === null || requestKey === null) return;
    let ignore = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = () => {
      const previous = cache.get(requestKey);
      let pending = previous?.pending;
      if (!pending) {
        pending = fetchNetworkSummary({ baseUrl, port, sport }).then(
          (summary) => {
            const entry = { summary, updatedAt: Date.now() };
            cache.set(requestKey, entry);
            return entry;
          },
          (caught: unknown) => {
            const entry = {
              summary: previous?.summary,
              error: caught instanceof Error ? caught.message : String(caught),
              updatedAt: Date.now(),
            };
            cache.set(requestKey, entry);
            return entry;
          },
        );
        cache.set(requestKey, { ...previous, pending });
      }
      updateView((version) => version + 1);
      pending.then(() => {
        if (ignore) return;
        updateView((version) => version + 1);
        if (refreshIntervalMs) timer = setTimeout(load, refreshIntervalMs);
      });
    };
    const cached = cache.get(requestKey);
    if (cached?.pending || cached?.updatedAt === undefined) {
      load();
    } else if (refreshIntervalMs) {
      timer = setTimeout(load, Math.max(0, cached.updatedAt + refreshIntervalMs - Date.now()));
    }
    return () => {
      ignore = true;
      if (timer !== undefined) clearTimeout(timer);
    };
  }, [baseUrl, port, sport, requestKey, refreshIntervalMs, cache]);

  const summary = current?.summary;
  const error = current?.error;
  const loading = port !== null && !summary && !error;
  const refreshing = requestKey !== null && Boolean(cache.get(requestKey)?.pending);

  return (
    <section className="analytics">
      <h2>
        <span>
          <span className="pill-label">Analytics:</span> {sport.toUpperCase()}
        </span>
        {(loading || refreshing) && (
          <span className="refreshing-indicator">
            <span
              className="spinner"
              role="img"
              aria-label={loading ? "Loading network summary" : "Refreshing network summary"}
            />
            <span>{loading ? "Loading..." : "Refreshing..."}</span>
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
