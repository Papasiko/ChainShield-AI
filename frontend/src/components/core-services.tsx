"use client";

import { useEffect, useState } from "react";

type CheckName = "postgres" | "neo4j" | "valkey";
type CheckState = boolean | null;
type Checks = Record<CheckName, CheckState>;

const labels: Array<{ key: CheckName; name: string; description: string; symbol: string; className: string }> = [
  { key: "postgres", name: "PostgreSQL", description: "System of record", symbol: "P", className: "db" },
  { key: "neo4j", name: "Neo4j", description: "Graph projection", symbol: "N", className: "graph" },
  { key: "valkey", name: "Valkey", description: "Cache & task broker", symbol: "V", className: "queue" },
];

function statusLabel(state: CheckState): string {
  if (state === true) return "HEALTHY";
  if (state === false) return "UNAVAILABLE";
  return "CHECKING";
}

export function CoreServices() {
  const [checks, setChecks] = useState<Checks>({ postgres: null, neo4j: null, valkey: null });

  useEffect(() => {
    const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";
    let active = true;
    let controller: AbortController | undefined;

    const refresh = async () => {
      controller?.abort();
      controller = new AbortController();
      try {
        const response = await fetch(`${baseUrl}/system/ready`, {
          signal: controller.signal,
          cache: "no-store",
        });
        const payload = (await response.json()) as { checks?: Partial<Record<CheckName, boolean>> };
        if (!active) return;
        setChecks({
          postgres: typeof payload.checks?.postgres === "boolean" ? payload.checks.postgres : null,
          neo4j: typeof payload.checks?.neo4j === "boolean" ? payload.checks.neo4j : null,
          valkey: typeof payload.checks?.valkey === "boolean" ? payload.checks.valkey : null,
        });
      } catch {
        if (active) setChecks({ postgres: false, neo4j: false, valkey: false });
      }
    };

    void refresh();
    const interval = window.setInterval(() => void refresh(), 20000);
    return () => {
      active = false;
      controller?.abort();
      window.clearInterval(interval);
    };
  }, []);

  return (
    <>
      {labels.map((service) => {
        const state = checks[service.key];
        return (
          <div className="service-row" key={service.key}>
            <div className={`service-symbol service-symbol--${service.className}`}>{service.symbol}</div>
            <div className="service-copy"><strong>{service.name}</strong><span>{service.description}</span></div>
            <span className={`service-state ${state === false ? "service-state--down" : state === null ? "service-state--pending" : ""}`} aria-live="polite">
              {statusLabel(state)}
            </span>
          </div>
        );
      })}
    </>
  );
}
