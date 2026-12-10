export interface RankingRow {
  rank: number;
  team: string;
  score: string;
  averageScore: string;
}

const HEADER = ["Rank", "Team Name", "Tournament Score", "Average Tournament Score"];

export interface ParsedRanking {
  // Text that precedes the CSV header, such as the completion message.
  summary: string | null;
  rows: RankingRow[];
}

// Parses the simulation output: optional summary lines, then the ranking CSV.
// Returns null when no ranking CSV is found.
export function parseRankingCsv(text: string): ParsedRanking | null {
  const lines = text
    .split("\n")
    .map((line) => line.replace(/\r$/, ""))
    .filter((line) => line.length > 0);
  const headerIndex = lines.findIndex((line) => isHeader(parseCsvLine(line)));
  if (headerIndex === -1) return null;
  const rows: RankingRow[] = [];
  for (const line of lines.slice(headerIndex + 1)) {
    const cells = parseCsvLine(line);
    if (cells.length !== 4 || !/^\d+$/.test(cells[0])) return null;
    rows.push({
      rank: Number(cells[0]),
      team: cells[1],
      score: cells[2],
      averageScore: cells[3],
    });
  }
  const summary = lines.slice(0, headerIndex).join("\n") || null;
  return { summary, rows };
}

function isHeader(cells: string[]): boolean {
  return cells.length === HEADER.length && cells.every((cell, i) => cell === HEADER[i]);
}

function parseCsvLine(line: string): string[] {
  const cells: string[] = [];
  let current = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (quoted) {
      if (char === '"' && line[i + 1] === '"') {
        current += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        current += char;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ",") {
      cells.push(current);
      current = "";
    } else {
      current += char;
    }
  }
  cells.push(current);
  return cells;
}
