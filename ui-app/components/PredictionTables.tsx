import { useState } from "react";
import { formatDuration } from "@/lib/format-duration";
import {
  CURB_STOMP_FACTORS,
  formatDataDate,
  isCurbStomp,
  isNailBiter,
  NAIL_BITER_PERCENTS,
  predict,
  recentPickTone,
  scoredMatchup,
  upcomingPickTone,
  winnerLabel,
  type PredictionSchedule,
} from "@/lib/predictions";

interface PredictionTablesProps {
  schedule: PredictionSchedule;
  scores: ReadonlyMap<string, string>;
  networksUsed?: number | null;
  elapsedMillis?: number | null;
}

// Shows recent results with the whole row colored by whether the SportsNet prediction was correct.
export function PredictionTables({ schedule, scores, networksUsed = null, elapsedMillis = null }: PredictionTablesProps) {
  const [curbStompFactor, setCurbStompFactor] = useState<number>(100);
  const [nailBiterPercent, setNailBiterPercent] = useState<number>(50);
  return (
    <>
      <p className="predictions-meta">
        {networksUsed !== null && (
          <span>
            <span className="pill-label">Number of networks used</span> <strong>{networksUsed}</strong>
          </span>
        )}
        {elapsedMillis !== null && (
          <span>
            <span className="pill-label">Elapsed time</span> <strong>{formatDuration(elapsedMillis / 1000)}</strong>
          </span>
        )}
        {schedule.dataDate && (
          <span>
            <span className="pill-label">CSV data date</span> {formatDataDate(schedule.dataDate)}
          </span>
        )}
        {schedule.bdlDataDate && (
          <span>
            <span className="pill-label">BDL data date</span> {formatDataDate(schedule.bdlDataDate)}
          </span>
        )}
      </p>

      <details>
        <summary>
          <strong>Recent games ({schedule.windowStart} to {schedule.today})</strong>
        </summary>
        {schedule.recent.length === 0 ? (
          <p>No final games in the lookback window.</p>
        ) : (
          <table className="prediction-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Matchup</th>
                <th>Final Score</th>
              </tr>
            </thead>
            <tbody>
              {schedule.recent.map((game) => {
                const prediction = predict(game, scores);
                const tone = recentPickTone(game, scores);
                const rowClass = tone === "incorrect" ? "pick-incorrect" : undefined;
                return (
                  <tr key={game.id}>
                    <td className={rowClass}>{game.date}</td>
                    <td className={rowClass}>{scoredMatchup(game, prediction)}</td>
                    <td className={`pick pick-${tone}`}>{`${game.awayScore} - ${game.homeScore}`}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </details>

      <details>
        <summary>
          <strong>Upcoming games</strong>
        </summary>
        <table className="prediction-table">
          <thead>
            <tr className="control-row">
              <th />
              <th>
                <span className="control-pills">
                  <select
                    className="pill-label curb-stomp curb-stomp-select"
                    aria-label="Curb stomp factor"
                    value={curbStompFactor}
                    onChange={(event) => setCurbStompFactor(Number(event.target.value))}
                  >
                    {CURB_STOMP_FACTORS.map((factor) => (
                      <option key={factor} value={factor}>
                        CURB STOMP {factor}X
                      </option>
                    ))}
                  </select>{" "}
                  <select
                    className="pill-label nail-biter nail-biter-select"
                    aria-label="Nail biter threshold"
                    value={nailBiterPercent}
                    onChange={(event) => setNailBiterPercent(Number(event.target.value))}
                  >
                    {NAIL_BITER_PERCENTS.map((percent) => (
                      <option key={percent} value={percent}>
                        NAIL BITER {percent}%
                      </option>
                    ))}
                  </select>
                </span>
              </th>
              <th className="road-win-cell">
                <span className="pill-label pick-visitor">ROAD WIN</span>
              </th>
            </tr>
            <tr>
              <th>Date</th>
              <th>
                Matchup <span className="section-note">AWAY (NETWORK SCORE) AT HOME (NETWORK SCORE)</span>
              </th>
              <th>Predicted Winner</th>
            </tr>
          </thead>
          <tbody>
            {schedule.upcoming.length === 0 ? (
              <tr>
                <td colSpan={3}>No upcoming games.</td>
              </tr>
            ) : (
              schedule.upcoming.map((game) => {
                const prediction = predict(game, scores);
                return (
                  <tr key={game.id}>
                    <td>{game.date}</td>
                    <td className={isNailBiter(prediction, nailBiterPercent) ? "nail-biter" : isCurbStomp(prediction, curbStompFactor) ? "curb-stomp" : undefined}>{scoredMatchup(game, prediction)}</td>
                    <td className={`pick pick-${upcomingPickTone(game, scores)}`}>{winnerLabel(prediction.winner)}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </details>
    </>
  );
}
