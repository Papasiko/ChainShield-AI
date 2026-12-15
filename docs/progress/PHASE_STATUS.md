# ChainShield AI — Phase Status

Last updated: 2026-12-11

## Phase 0 — Foundation

Status: **Implemented on the user's Windows/Docker environment**

- FastAPI health/readiness endpoints.
- PostgreSQL, Neo4j and Valkey Compose services with health checks and persistent volumes.
- Next.js operator shell.
- Local secret bootstrap, loopback-only published ports, resource limits and baseline hardening.
- User verified `/system/health`, `/system/ready` and frontend HTTP 200 on the local machine.

## Phase 1 — Direct wallet screening foundation

Status: **Implemented in source; awaiting user's Docker rebuild and integration verification**

- PostgreSQL schema for supported chains, sanctions sources, versioned snapshots, sanctioned entities, sanctioned wallet addresses and screening audit history. Schema bootstrap is idempotent and seeds Ethereum Mainnet (chain ID 1).
- `GET /v1/chains`.
- `POST /v1/screening/wallet` validates EVM address syntax, performs case-insensitive exact direct-address lookup against active official snapshots, and records each completed screening.
- Results retain source/jurisdiction/entity/snapshot provenance for matches and record the precise active official Snapshot IDs used during each screening, including no-match outcomes.
- When no active official snapshots exist, the API explicitly marks `NO_KNOWN_MATCH` as unverified. It never describes the wallet as clean.
- Dashboard form wired to the API.
- Backend unit tests: **13 passed** in the assistant's build environment.

### Not implemented in Phase 1

- No official sanctions data has been imported. No production source feed is connected.
- No EVM transaction ingestion, balance/flow analysis, graph exposure, hop traversal, bridge correlation, case management, identity/RBAC or automatic enforcement.
- `NO_KNOWN_MATCH` does not mean low risk or clean. The exact matching logic is only as complete as imported official snapshots.

### Verification limitations

- Backend unit tests and Python bytecode compilation ran in the build environment.
- Docker image rebuild, real PostgreSQL schema application and API/UI end-to-end testing must be confirmed on the user's machine.
- Frontend npm lint/typecheck/build have not been run in this build environment.
- No external sanctions source data has been fetched or imported.

## Phase 1 acceptance note

The user previously verified the Phase 1 and Phase 2A endpoints on the local Windows/Docker installation. The current acceptance gate is the Phase 2B rebuild and live Ethereum RPC/database/UI verification described below.


## Phase 2A — TRON USDT issuer-status adapter (0.3.0)

Implemented: TRON mainnet registry entry, Base58Check mainnet address validation, read-only `getBlackListStatus(address)` call against Tether's official TRC20 USDT contract, optional provider API key, bounded RPC timeout, explicit 503 on provider/contract errors, and PostgreSQL audit history. The dashboard now has a separate TRON USDT status panel. This check is not sanctions screening and says nothing about other assets or networks.

Not yet implemented: Ethereum USDT blacklist adapter, official sanctions feed ingestion, transaction exposure, graph analysis, or investigations.


## Phase 2B — Ethereum USDT issuer-status adapter (0.4.0)

Implemented in source: Ethereum Mainnet read-only JSON-RPC adapter for Tether USDT `isBlackListed(address)`, EVM address validation, block-pinned `eth_call`, Ethereum Mainnet `eth_chainId` verification, configurable RPC URL/timeout, explicit HTTP 503 on provider/JSON-RPC/contract-result errors, PostgreSQL audit history including the queried block number, separate dashboard panel, and OpenAPI contract. No transaction is created, signed or broadcast.

The adapter uses Tether's published Ethereum USDT contract address. The returned status applies only to USDT on Ethereum; it is not sanctions clearance and does not describe TRON or other assets/networks. The default public RPC endpoint can be rate-limited or unreachable; configure `ETHEREUM_RPC_URL` to a trusted provider when needed.

### Verification

- Backend unit tests: **26 passed** in the assistant's build environment (including the prior project tests and five Ethereum tests).
- The Ethereum contract call is mocked in unit tests. A live Ethereum RPC call, Docker rebuild, actual PostgreSQL schema migration and frontend end-to-end interaction still require verification on the user's Windows/Docker environment.
- The schema change is additive and idempotent: `block_number BIGINT` is added to the existing `usdt_freeze_checks` table; existing TRON rows remain intact and the TRON insert does not require a block number.


### Current acceptance gate

On the user's Windows/Docker environment: install the Phase 2B source package, rebuild the API/frontend, confirm the new OpenAPI route and additive PostgreSQL column, then perform one real read-only Ethereum RPC check. Confirm that the returned `block_number` is present and the audit row is written. The public endpoint default may be unavailable from some networks; configure a trusted `ETHEREUM_RPC_URL` if needed.
