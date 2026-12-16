import { parseRankingCsv, rankingCsv, rankingFileName } from "@/lib/ranking-table";

interface RankingTableProps {
  text: string;
  sport: string;
  tournamentYear: unknown;
}

// Shows simulation output as a table. Output that is not a ranking is shown as plain text.
export function RankingTable({ text, sport, tournamentYear }: RankingTableProps) {
  const parsed = parseRankingCsv(text);
  if (!parsed) {
    return <pre>{text}</pre>;
  }
  const download = () => {
    const blob = new Blob([rankingCsv(parsed)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = rankingFileName(sport, tournamentYear, new Date());
    link.click();
    URL.revokeObjectURL(url);
  };
  return (
    <details className="ranking" open>
      <summary>Tournament ranking</summary>
      {parsed.summary && <p>{parsed.summary}</p>}
      <button type="button" onClick={download}>
        Download CSV
      </button>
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
