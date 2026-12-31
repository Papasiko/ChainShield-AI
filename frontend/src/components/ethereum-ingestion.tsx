"use client";

import { useEffect, useState } from "react";

type IngestionStatus = {
  network: string;
  chain_id: number;
  enabled: boolean;
  first_block_number: number | null;
  latest_block_number: number | null;
  latest_block_hash: string | null;
  total_blocks: number;
  processed_blocks: number;
  pending_transaction_blocks: number;
  total_transactions: number;
  total_receipts: number;
  total_logs: number;
  total_token_transfers: number;
};

type EthereumTransaction = {
  tx_hash: string;
  block_number: number;
  block_hash: string;
  transaction_index: number;
  from_address: string;
  to_address: string | null;
  nonce: string;
  gas_limit: string;
  value_raw: string;
  input_data: string;
  observed_at: string;
  receipt_status: number | null;
  gas_used: string | null;
  token_transfer_count: number;
};

type TransactionsResponse = {
  total: number;
  limit: number;
  offset: number;
  items: EthereumTransaction[];
};

function formatNumber(value: number): string {
  return value.toLocaleString("en-US");
}

function shorten(value: string | null): string {
  if (!value) return "Contract creation";
  return `${value.slice(0, 8)}...${value.slice(-6)}`;
}

function formatWei(value: string): string {
  if (!/^\d+$/.test(value)) return `${value} wei`;

  const normalized = value.replace(/^0+(?=\d)/, "");
  const padded = normalized.padStart(19, "0");
  const whole = padded.slice(0, -18).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const fraction = padded.slice(-18).replace(/0+$/, "");

  return `${whole}${fraction ? `.${fraction}` : ""} ETH`;
}

function transactionStatus(status: number | null): string {
  if (status === 1) return "SUCCESS";
  if (status === 0) return "FAILED";
  return "PENDING";
}

export function EthereumIngestion() {
  const [status, setStatus] = useState<IngestionStatus | null>(null);
  const [transactions, setTransactions] = useState<EthereumTransaction[]>([]);
  const [totalTransactions, setTotalTransactions] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8010";
    const controller = new AbortController();
    let active = true;

    const refresh = async () => {
      try {
        const [statusResponse, transactionsResponse] = await Promise.all([
          fetch(`${baseUrl}/v1/ethereum/ingestion/status`, {
            signal: controller.signal,
            cache: "no-store",
          }),
          fetch(`${baseUrl}/v1/ethereum/transactions?limit=8&offset=0`, {
            signal: controller.signal,
            cache: "no-store",
          }),
        ]);

        if (!statusResponse.ok || !transactionsResponse.ok) {
          throw new Error("Ethereum data API returned an error.");
        }

        const [statusPayload, transactionsPayload] = await Promise.all([
          statusResponse.json() as Promise<IngestionStatus>,
          transactionsResponse.json() as Promise<TransactionsResponse>,
        ]);

        if (!active) return;

        setStatus(statusPayload);
        setTransactions(transactionsPayload.items);
        setTotalTransactions(transactionsPayload.total);
        setError(null);
      } catch {
        if (active && !controller.signal.aborted) {
          setError("Ethereum ingestion data is currently unavailable.");
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    void refresh();
    const interval = window.setInterval(() => void refresh(), 20000);

    return () => {
      active = false;
      controller.abort();
      window.clearInterval(interval);
    };
  }, []);

  return (
    <section className="ethereum-data-panel panel-card" aria-label="Ethereum ingestion">
      <div className="panel-heading">
        <div>
          <h2>Ethereum Mainnet Indexer</h2>
          <p>Locally indexed blocks, transactions and ERC-20 transfers</p>
        </div>
        <span className={`ingestion-label ${status?.enabled ? "ingestion-label--enabled" : ""}`}>
          {loading && !status ? "CHECKING" : status?.enabled ? "CONFIGURED" : "DISABLED"}
        </span>
      </div>

      {error && <p className="ingestion-error" role="status">{error}</p>}

      {status && (
        <>
          <div className="ingestion-metrics">
            <div className="ingestion-metric">
              <span>Latest block</span>
              <strong>{status.latest_block_number === null ? "—" : formatNumber(status.latest_block_number)}</strong>
            </div>
            <div className="ingestion-metric">
              <span>Indexed blocks</span>
              <strong>{formatNumber(status.total_blocks)}</strong>
            </div>
            <div className="ingestion-metric">
              <span>Transactions</span>
              <strong>{formatNumber(status.total_transactions)}</strong>
            </div>
            <div className="ingestion-metric">
              <span>ERC-20 transfers</span>
              <strong>{formatNumber(status.total_token_transfers)}</strong>
            </div>
          </div>

          <div className="ingestion-progress">
            <span>Transaction processing</span>
            <strong>
              {formatNumber(status.processed_blocks)} / {formatNumber(status.total_blocks)} blocks
            </strong>
          </div>

          <div className="ingestion-progress-track" role="progressbar"
            aria-valuemin={0}
            aria-valuemax={status.total_blocks}
            aria-valuenow={status.processed_blocks}>
            <span style={{
              width: `${status.total_blocks > 0
                ? Math.min(100, (status.processed_blocks / status.total_blocks) * 100)
                : 0}%`,
            }} />
          </div>

          <div className="ingestion-secondary">
            <span>Pending blocks: {formatNumber(status.pending_transaction_blocks)}</span>
            <span>Receipts: {formatNumber(status.total_receipts)}</span>
            <span>Logs: {formatNumber(status.total_logs)}</span>
          </div>

          <div className="ingestion-transactions-heading">
            <div>
              <h3>Recent transactions</h3>
              <p>{formatNumber(totalTransactions)} indexed transactions</p>
            </div>
            <span>LAST 8</span>
          </div>

          {transactions.length > 0 ? (
            <div className="ingestion-table-wrap">
              <table className="ingestion-table">
                <thead>
                  <tr>
                    <th>Transaction</th>
                    <th>Block</th>
                    <th>From / To</th>
                    <th>Value</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {transactions.map((transaction) => (
                    <tr key={transaction.tx_hash}>
                      <td>
                        <span className="ingestion-hash" title={transaction.tx_hash}>
                          {shorten(transaction.tx_hash)}
                        </span>
                      </td>
                      <td>{formatNumber(transaction.block_number)}</td>
                      <td>
                        <span title={transaction.from_address}>{shorten(transaction.from_address)}</span>
                        <span className="ingestion-address-arrow">→</span>
                        <span title={transaction.to_address ?? ""}>{shorten(transaction.to_address)}</span>
                      </td>
                      <td>{formatWei(transaction.value_raw)}</td>
                      <td>
                        <span className={`transaction-status transaction-status--${transaction.receipt_status === 1
                          ? "success" : transaction.receipt_status === 0 ? "failed" : "pending"}`}>
                          {transactionStatus(transaction.receipt_status)}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="ingestion-empty">
              No indexed transactions yet. Start the Ethereum ingestion worker to populate this view.
            </div>
          )}
        </>
      )}

      {!status && !loading && (
        <div className="ingestion-empty">
          {error ?? "No Ethereum ingestion status is available."}
        </div>
      )}
    </section>
  );
}