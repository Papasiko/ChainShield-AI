"use client";

import { useEffect, useState } from "react";

type ApiState = "checking" | "online" | "offline";

export function ApiStatus() {
  const [state, setState] = useState<ApiState>("checking");

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 4000);
    const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

    fetch(`${baseUrl}/system/health`, { signal: controller.signal, cache: "no-store" })
      .then((response) => setState(response.ok ? "online" : "offline"))
      .catch(() => setState("offline"))
      .finally(() => window.clearTimeout(timer));

    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, []);

  const label = state === "online" ? "API online" : state === "offline" ? "API unavailable" : "Checking API";
  return (
    <span className={`api-status api-status--${state}`} aria-live="polite">
      <span className="status-dot" aria-hidden="true" />
      {label}
    </span>
  );
}
