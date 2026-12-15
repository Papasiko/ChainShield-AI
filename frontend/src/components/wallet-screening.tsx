"use client";

import { useState } from "react";
import type { FormEvent } from "react";

type MatchRecord = {
  source_code: string;
  source_name: string;
  jurisdiction: string;
  source_version: string;
  official_url: string | null;
  snapshot_sha256: string | null;
  entity_name: string;
  entity_type: string;
  program: string | null;
  source_entry_id: string | null;
  imported_at: string;
};

type ScreeningResult = {
  screening_id: string;
  chain_id: number;
  address: string;
  normalized_address: string;
  result: "OFFICIAL_SANCTIONS_MATCH" | "NO_KNOWN_MATCH";
  checked_at: string;
  engine_version: string;
  matched_records: MatchRecord[];
  coverage: {
    official_snapshots_loaded: number;
    latest_snapshot_imported_at: string | null;
    exact_direct_address_match: boolean;
    graph_exposure_checked: boolean;
    snapshots: Array<{
      source_code: string;
      source_version: string;
      snapshot_sha256: string | null;
      imported_at: string;
    }>;
  };
  interpretation: string;
};

const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

export function WalletScreening() {
  const [address, setAddress] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ScreeningResult | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setResult(null);
    setIsSubmitting(true);

    try {
      const response = await fetch(`${apiBaseUrl}/v1/screening/wallet`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chain_id: 1, address: address.trim() }),
        cache: "no-store",
      });

      const payload = (await response.json()) as ScreeningResult | { detail?: string };
      if (!response.ok) {
        const detail = "detail" in payload ? payload.detail : undefined;
        throw new Error(detail ?? `Screening request failed (HTTP ${response.status}).`);
      }
      setResult(payload as ScreeningResult);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to complete the screening request.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="screening-panel" aria-labelledby="wallet-screening-title">
      <div className="screening-panel-heading">
        <div>
          <div className="eyebrow">DIRECT ADDRESS CHECK <span>·</span> PHASE 1</div>
          <h2 id="wallet-screening-title">Wallet screening</h2>
          <p>Check an EVM address against active official sanctions records loaded into this instance.</p>
        </div>
        <span className="chain-chip"><i /> ETHEREUM MAINNET · 1</span>
      </div>

      <form className="screening-form" onSubmit={handleSubmit}>
        <label htmlFor="wallet-address">Wallet address</label>
        <div className="screening-input-row">
          <input
            id="wallet-address"
            name="address"
            type="text"
            inputMode="text"
            autoComplete="off"
            spellCheck={false}
            placeholder="0x…"
            value={address}
            onChange={(event) => setAddress(event.target.value)}
            maxLength={42}
            required
            aria-describedby="wallet-address-help"
          />
          <button type="submit" className="button button--primary screening-submit" disabled={isSubmitting || !address.trim()}>
            {isSubmitting ? "Screening…" : "Screen address"}
            {!isSubmitting && <span>→</span>}
          </button>
        </div>
        <div className="screening-form-footer">
          <span id="wallet-address-help">Enter a 42-character, 0x-prefixed EVM address.</span>
          <span>Read-only · No wallet connection required</span>
        </div>
      </form>

      {error && <div className="screening-error" role="alert">{error}</div>}

      {result && (
        <div className="screening-result" aria-live="polite">
          <div className="result-topline">
            <div>
              <span className={`result-status ${result.result === "OFFICIAL_SANCTIONS_MATCH" ? "result-status--match" : "result-status--unknown"}`}>
                <i /> {result.result.replaceAll("_", " ")}
              </span>
              <div className="result-address">{result.address}</div>
            </div>
            <div className="result-id">ID · {result.screening_id.slice(0, 8).toUpperCase()}</div>
          </div>

          <p className="result-interpretation">{result.interpretation}</p>

          <div className="coverage-grid">
            <div><span>Official snapshots loaded</span><strong>{result.coverage.official_snapshots_loaded}</strong></div>
            <div><span>Match method</span><strong>Exact address</strong></div>
            <div><span>Graph exposure</span><strong>Not checked</strong></div>
          </div>

          {result.coverage.snapshots.length > 0 && (
            <div className="coverage-snapshots">
              <h3>Official data coverage used for this check</h3>
              {result.coverage.snapshots.map((snapshot) => (
                <div className="coverage-snapshot" key={`${snapshot.source_code}-${snapshot.source_version}`}>
                  <strong>{snapshot.source_code} · {snapshot.source_version}</strong>
                  <span>{snapshot.snapshot_sha256 ? `SHA-256 ${snapshot.snapshot_sha256}` : "No dataset hash recorded"}</span>
                </div>
              ))}
            </div>
          )}

          {result.matched_records.length > 0 && (
            <div className="matched-records">
              <h3>Matched official records</h3>
              {result.matched_records.map((record) => (
                <article className="matched-record" key={`${record.source_code}-${record.source_version}-${record.source_entry_id ?? record.entity_name}`}>
                  <div><strong>{record.entity_name}</strong><span>{record.entity_type} · {record.jurisdiction}</span></div>
                  <div><strong>{record.source_name}</strong><span>{record.source_code} · {record.source_version}</span>
                  {record.official_url && <a href={record.official_url} target="_blank" rel="noreferrer">Official source record ↗</a>}</div>
                </article>
              ))}
            </div>
          )}

          <div className="result-meta">Checked {new Date(result.checked_at).toLocaleString()} · Engine {result.engine_version}</div>
        </div>
      )}

      {!result && !error && (
        <div className="screening-empty">
          <span className="empty-icon">⌕</span>
          <strong>Ready to screen an address</strong>
          <p>Only exact direct-address matches are evaluated in this phase. Transaction exposure and graph analysis are not enabled.</p>
        </div>
      )}
    </section>
  );
}
