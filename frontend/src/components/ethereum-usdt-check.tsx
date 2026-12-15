"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import {
  getApiErrorMessage,
  validateWalletAddress,
} from "../lib/address-validation";

type FreezeResult = {
  check_id: string;
  network: "ETHEREUM_MAINNET";
  address: string;
  asset: "USDT";
  contract_address: string;
  status: "BLACKLISTED" | "NOT_BLACKLISTED";
  checked_at: string;
  block_number: number;
  check_type: "LIVE_READ_ONLY_CONTRACT_QUERY";
  official_source: string;
  contract_explorer: string;
  interpretation: string;
};

const apiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";

export function EthereumUsdtCheck() {
  const [address, setAddress] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<FreezeResult | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setError(null);
    setResult(null);

    const validationError = validateWalletAddress(address, "ETHEREUM");

    if (validationError) {
      setError(validationError);
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(
        `${apiBaseUrl}/v1/screening/ethereum-usdt-freeze`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ address: address.trim() }),
          cache: "no-store",
        },
      );

      const payload: unknown = await response.json().catch(() => null);

      if (!response.ok) {
        throw new Error(
          getApiErrorMessage(
            payload,
            `Ethereum check failed (HTTP ${response.status}).`,
          ),
        );
      }

      setResult(payload as FreezeResult);
    } catch (caught) {
      setError(
        caught instanceof Error
          ? caught.message
          : "Unable to query the Ethereum USDT contract.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      className="screening-panel ethereum-check-panel"
      aria-labelledby="ethereum-usdt-title"
    >
      <div className="screening-panel-heading">
        <div>
          <div className="eyebrow">
            ISSUER STATUS CHECK <span>|</span> ETHEREUM
          </div>
          <h2 id="ethereum-usdt-title">
            Ethereum | USDT blacklist status
          </h2>
          <p>
            Read-only live query against Tether&apos;s official ERC20
            contract. No wallet connection or transaction signing.
          </p>
        </div>

        <span className="chain-chip">
          <i /> ETHEREUM MAINNET | ERC20
        </span>
      </div>

      <form className="screening-form" onSubmit={submit}>
        <label htmlFor="ethereum-wallet-address">
          Ethereum address
        </label>

        <div className="screening-input-row">
          <input
            id="ethereum-wallet-address"
            name="ethereumAddress"
            type="text"
            inputMode="text"
            autoComplete="off"
            spellCheck={false}
            placeholder="0x..."
            value={address}
            onChange={(event) => setAddress(event.target.value)}
            maxLength={128}
            required
            aria-describedby="ethereum-address-help"
          />

          <button
            type="submit"
            className="button button--primary screening-submit"
            disabled={loading || !address.trim()}
          >
            {loading ? "Checking..." : "Check USDT status"}
          </button>
        </div>

        <div className="screening-form-footer">
          <span id="ethereum-address-help">
            Enter a valid 42-character Ethereum address starting with 0x.
          </span>
          <span>Live contract query | Read-only</span>
        </div>
      </form>

      {error && (
        <div className="screening-error" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div className="screening-result" aria-live="polite">
          <div className="result-topline">
            <div>
              <span
                className={`result-status ${
                  result.status === "BLACKLISTED"
                    ? "result-status--match"
                    : "result-status--unknown"
                }`}
              >
                <i /> {result.status.replaceAll("_", " ")}
              </span>

              <div className="result-address">{result.address}</div>
            </div>

            <div className="result-id">
              ID | {result.check_id.slice(0, 8).toUpperCase()}
            </div>
          </div>

          <p className="result-interpretation">
            {result.interpretation}
          </p>

          <div className="coverage-grid coverage-grid--two">
            <div>
              <span>Asset</span>
              <strong>USDT | ERC20</strong>
            </div>

            <div>
              <span>Ethereum block</span>
              <strong>{result.block_number.toLocaleString()}</strong>
            </div>
          </div>

          <div className="result-meta">
            Checked {new Date(result.checked_at).toLocaleString()} |
            Contract {result.contract_address}
          </div>

          <div className="coverage-snapshot">
            <a
              href={result.official_source}
              target="_blank"
              rel="noreferrer"
            >
              Tether supported protocols
            </a>
            {" | "}
            <a
              href={result.contract_explorer}
              target="_blank"
              rel="noreferrer"
            >
              View contract on Etherscan
            </a>
          </div>
        </div>
      )}

      {!result && !error && (
        <div className="screening-empty">
          <span className="empty-icon">ETH</span>
          <strong>Ready to check Ethereum USDT status</strong>
          <p>
            This check reports only the blacklist state returned by the
            Ethereum USDT contract. It is separate from sanctions screening.
          </p>
        </div>
      )}
    </section>
  );
}