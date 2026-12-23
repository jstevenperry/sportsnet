import { formatDuration } from "@/lib/format-duration";
import {
  formatDataDate,
  formatOddsDateTime,
  formatPrice,
  isPotentialUpset,
  predict,
  recentPickTone,
  upcomingPickTone,
  winnerLabel,
  type Prediction,
  type PredictionSchedule,
  type ScheduleGame,
} from "@/lib/predictions";

interface PredictionTablesProps {
  schedule: PredictionSchedule;
  scores: ReadonlyMap<string, string>;
  networksUsed?: number | null;
  elapsedMillis?: number | null;
}

function LinkedText({ text, href }: { text: string; href?: string }) {
  if (!href) return <>{text}</>;
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="odds-link">
      {text}
    </a>
  );
}

// Same text as matchupWithH2h, with each price linked when the odds provide its link.
function MatchupCell({ game, prediction }: { game: ScheduleGame; prediction: Prediction }) {
  const h2h = game.h2h;
  return (
    <>
      {game.awayTeam} (<LinkedText text={formatPrice(h2h?.away)} href={h2h?.away_link} />,{prediction.awayScore ?? "-"}) at{" "}
      {game.homeTeam} (<LinkedText text={formatPrice(h2h?.home)} href={h2h?.home_link} />,{prediction.homeScore ?? "-"})
    </>
  );
}

function DateCell({ game, className }: { game: ScheduleGame; className?: string }) {
  return (
    <td className={className}>
      <LinkedText text={game.date} href={game.h2h?.event_link} />
    </td>
  );
}

// Shows recent results with the whole row colored by whether the SportsNeurd prediction was correct.
export function PredictionTables({ schedule, scores, networksUsed = null, elapsedMillis = null }: PredictionTablesProps) {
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
        {schedule.oddsDataDate && (
          <span>
            <span className="pill-label">Odds data date</span> {formatOddsDateTime(schedule.oddsDataDate)}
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
                <th>Matchup <span className="section-note">AWAY (H2H,NETWORK SCORE) AT HOME (H2H,NETWORK SCORE)</span></th>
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
                    <DateCell game={game} className={rowClass} />
                    <td className={rowClass}><MatchupCell game={game} prediction={prediction} /></td>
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
        <table className="prediction-table upcoming-table">
          <thead>
            <tr className="control-row">
              <th />
              <th />

              <th className="road-win-cell">
                <span className="pill-label pick-visitor">ROAD WIN</span>
                <span className="pill-label upset-pill">UPSET</span>
              </th>
            </tr>
            <tr>
              <th>Date</th>
              <th>
                Matchup <span className="section-note">AWAY (H2H,NETWORK SCORE) AT HOME (H2H,NETWORK SCORE)</span>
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
                    <DateCell game={game} className={isPotentialUpset(game, prediction) ? "upset-cell" : undefined} />
                    <td className={isPotentialUpset(game, prediction) ? "upset-cell" : undefined}><MatchupCell game={game} prediction={prediction} /></td>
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
