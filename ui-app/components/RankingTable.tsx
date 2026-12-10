import { parseRankingCsv } from "@/lib/ranking-table";

interface RankingTableProps {
  text: string;
}

// Shows simulation output as a table. Output that is not a ranking is shown as plain text.
export function RankingTable({ text }: RankingTableProps) {
  const parsed = parseRankingCsv(text);
  if (!parsed) {
    return <pre>{text}</pre>;
  }
  return (
    <details className="ranking" open>
      <summary>Tournament ranking</summary>
      {parsed.summary && <p>{parsed.summary}</p>}
      <table className="ranking-table">
        <thead>
          <tr>
            <th>Rank</th>
            <th>Team Name</th>
            <th>Tournament Score</th>
            <th>Average Tournament Score</th>
          </tr>
        </thead>
        <tbody>
          {parsed.rows.map((row) => (
            <tr key={row.rank}>
              <td>{row.rank}</td>
              <td>{row.team}</td>
              <td>{row.score}</td>
              <td>{row.averageScore}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
