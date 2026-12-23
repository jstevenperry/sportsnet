import type { Responder } from "@/lib/types";

interface ProcessListProps {
  responders: Responder[];
  selectedPort: number | null;
  onSelect: (port: number) => void;
}

export function ProcessList({
  responders,
  selectedPort,
  onSelect,
}: ProcessListProps) {
  if (responders.length === 0) {
    return <p>No responders found in the port range.</p>;
  }
  return (
    <ul>
      {responders.map((responder) => {
        const label =
          responder.kind === "sportsneurd"
            ? `Port ${responder.port} · SportsNeurd`
            : `Port ${responder.port} · unknown`;
        return (
          <li key={responder.port}>
            <button
              type="button"
              aria-pressed={selectedPort === responder.port}
              onClick={() => onSelect(responder.port)}
            >
              {label}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
