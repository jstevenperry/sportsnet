import { useState } from "react";
import type { YearCount } from "@/lib/analytics-client";

const WIDTH = 800;
const HEIGHT = 280;
const LEFT = 64;
const RIGHT = 12;
const TOP = 16;
const BOTTOM = 56;

const Y_GRID_TARGET = 4;

function roundAxis(maxCount: number): { step: number; yMax: number } {
  const raw = Math.max(1, maxCount / Y_GRID_TARGET);
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step =
    [1, 2, 5, 10].map((factor) => factor * magnitude).find((candidate) => candidate >= raw) ??
    10 * magnitude;
  return { step, yMax: step * Math.max(1, Math.ceil(maxCount / step)) };
}

function networkLabel(count: number): string {
  return `${count} ${count === 1 ? "network" : "networks"}`;
}

export function TrainingYearHistogram({
  rows,
  title = "Networks by training year",
}: {
  rows: YearCount[];
  title?: string;
}) {
  const [hovered, setHovered] = useState<{ index: number; label: string } | null>(null);
  if (rows.length === 0) return <p>(none)</p>;

  const counts = new Map(rows.map((row) => [row.year, row.networkCount]));
  const firstYear = Math.min(...rows.map((row) => row.year));
  const lastYear = Math.max(...rows.map((row) => row.year));
  const bars: { year: number; count: number }[] = [];
  for (let year = firstYear; year <= lastYear; year += 1) {
    bars.push({ year, count: counts.get(year) ?? 0 });
  }

  const maxCount = Math.max(...bars.map((bar) => bar.count));
  const { step: yStep, yMax } = roundAxis(maxCount);
  const gridValues = Array.from({ length: Math.round(yMax / yStep) + 1 }, (_, i) => i * yStep);
  const plotWidth = WIDTH - LEFT - RIGHT;
  const plotHeight = HEIGHT - TOP - BOTTOM;
  const slot = plotWidth / bars.length;
  const barWidth = slot * 0.8;
  const yFor = (value: number) => TOP + plotHeight - (value / yMax) * plotHeight;
  const xCenterFor = (index: number) => LEFT + slot * (index + 0.5);

  return (
    <div className="histogram">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={title}
      >
        <defs>
          <linearGradient id="histogram-bar-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ffcc99" />
            <stop offset="55%" stopColor="#cc99cc" />
            <stop offset="100%" stopColor="#9999ff" />
          </linearGradient>
          <filter id="histogram-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        {gridValues.map((value) => (
          <g key={value}>
            <line x1={LEFT} x2={WIDTH - RIGHT} y1={yFor(value)} y2={yFor(value)} className="histogram-grid" />
            <text x={LEFT - 6} y={yFor(value)} className="histogram-axis-y" dominantBaseline="middle">
              {value}
            </text>
          </g>
        ))}
        {bars.map((bar, index) => {
          const label = `${bar.year}: ${networkLabel(bar.count)}`;
          return (
            <g
              key={bar.year}
              tabIndex={0}
              aria-label={label}
              className="histogram-bar"
              onMouseEnter={() => setHovered({ index, label })}
              onMouseLeave={() => setHovered(null)}
              onFocus={() => setHovered({ index, label })}
              onBlur={() => setHovered(null)}
            >
              <rect
                x={xCenterFor(index) - barWidth / 2}
                y={yFor(bar.count)}
                width={barWidth}
                height={TOP + plotHeight - yFor(bar.count)}
                fill="url(#histogram-bar-fill)"
              />
              <text
                x={xCenterFor(index)}
                y={HEIGHT - BOTTOM + 14}
                className="histogram-axis-x"
                transform={`rotate(-45 ${xCenterFor(index)} ${HEIGHT - BOTTOM + 14})`}
              >
                {bar.year}
              </text>
            </g>
          );
        })}
      </svg>
      {hovered && (
        <div
          role="tooltip"
          className="histogram-tooltip"
          style={{ left: `${(xCenterFor(hovered.index) / WIDTH) * 100}%` }}
        >
          {hovered.label}
        </div>
      )}
    </div>
  );
}
