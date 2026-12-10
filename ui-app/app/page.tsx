"use client";

import { useEffect, useState } from "react";
import { ProcessList } from "@/components/ProcessList";
import { RunForm } from "@/components/RunForm";
import { RunTable } from "@/components/RunTable";
import { config } from "@/lib/config";
import { scanPorts, startPolling } from "@/lib/scanner";
import { requestShutdown } from "@/lib/shutdown-client";
import type { Responder } from "@/lib/types";

export default function Home() {
  const [responders, setResponders] = useState<Responder[]>([]);
  const [selectedPort, setSelectedPort] = useState<number | null>(null);
  const [shutdownMessage, setShutdownMessage] = useState<string | null>(null);

  useEffect(
    () =>
      startPolling({
        scan: () =>
          scanPorts({
            baseUrl: config.baseUrl,
            portStart: config.portStart,
            portEnd: config.portEnd,
            timeoutMs: config.portTimeoutMs,
          }),
        intervalMs: config.pollIntervalMs,
        onResults: setResponders,
      }),
    [],
  );

  const selected = responders.find((r) => r.port === selectedPort) ?? null;
  const busy =
    selected?.kind === "sportsnet" &&
    selected.status.runs.some((run) => run.state === "RUNNING");

  async function handleShutdown(port: number) {
    const result = await requestShutdown(config.baseUrl, port);
    setShutdownMessage(result.ok ? "Shutting down..." : result.message);
  }

  return (
    <main>
      <h1>SportsNet Control</h1>
      <div className="panels">
        <aside>
          <h2>Processes</h2>
          <ProcessList
            responders={responders}
            selectedPort={selectedPort}
            onSelect={(port) => {
              setSelectedPort(port);
              setShutdownMessage(null);
            }}
          />
        </aside>

        <div className="detail">
          {!selected && <p>Select a process to see its status.</p>}

          {selected?.kind === "unknown" && (
            <p>Port {selected.port} is not SportsNet.</p>
          )}

          {selected?.kind === "sportsnet" && (
            <>
              <section>
                <h2>Status on port {selected.port}</h2>
                <RunTable
                  runs={selected.status.runs}
                  baseUrl={config.baseUrl}
                  port={selected.port}
                />
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleShutdown(selected.port)}
                >
                  Shut down process
                </button>
                {shutdownMessage && <p>{shutdownMessage}</p>}
              </section>

              {busy ? (
                <p>This process is busy. Wait for the run to finish before starting another.</p>
              ) : (
                <RunForm
                  key={selected.port}
                  baseUrl={config.baseUrl}
                  port={selected.port}
                  sports={config.sports}
                />
              )}
            </>
          )}
        </div>
      </div>
    </main>
  );
}

