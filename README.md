# ChainShield AI

**Local-first EVM wallet screening and blockchain exposure investigation.**

ChainShield AI is an investigative decision-support platform designed for exchanges, financial institutions, compliance teams and investigative units. The product separates official sanctions-address matches, entity attribution, direct/indirect exposure, risk, confidence and human review status. It does not determine guilt, establish wallet ownership from graph proximity, or perform enforcement actions.

> **Current delivery status:** Phase 1 direct-screening foundation plus read-only USDT blacklist-status adapters for Ethereum and TRON (0.4.0). The API includes an Ethereum Mainnet and TRON Mainnet registry, direct-address sanctions screening, and issuer-status checks recorded in PostgreSQL. The database starts without official sanctions records; sanctions feed ingestion, transaction indexing, graph investigations, cases and reporting are not yet implemented.

## Product guardrails

- An on-chain graph relationship does not prove ownership, control, location, sanctions status or wrongdoing.
- `NO_KNOWN_MATCH` means no match was found in the sources, networks, time range and data coverage actually checked; it does not mean a wallet is clean.
- Exact official sanctions matching requires a supported address identifier, network context, source version and provenance.
- Risk, confidence and legal/compliance workflow status remain separate.
- No wallet connection, private key/seed phrase collection, transaction signing/broadcasting, freezing, blocking or automatic enforcement.
- Demo fixtures, when introduced, will be synthetic and explicitly labelled.

## Technology baseline

| Layer | Technology | Initial responsibility |
|---|---|---|
| Frontend | Next.js 16 / React 19 / TypeScript | Dark Enterprise operator workspace |
| API | Python 3.12 / FastAPI | API boundary and domain services |
| System of record | PostgreSQL 16 | Tenant/business records and evidence metadata |
| Graph projection | Neo4j Community 5.26 | Rebuildable address/transaction graph |
| Cache / broker | Valkey 9 | Cache, job coordination and locks |
| File storage | Local persistent volume | Evidence/export objects behind an adapter |
| Deployment | Docker Compose | Local/self-hosted development environment |

The architecture is a modular monolith with independently runnable workers when asynchronous workloads are introduced. Redis/MinIO in the original PRD draft are superseded for the initial implementation by Valkey and local file storage; see `docs/adr/0004-valkey-and-local-file-storage.md`.

## Requirements

- Windows 11 with Docker Desktop + WSL2, or Linux with Docker Engine and Compose plugin.
- Internet access for the initial Docker image and package downloads. Once images and dependencies are cached, local startup does not require a paid cloud service.
- Recommended developer machine: 16 GB RAM. Neo4j receives a constrained memory budget in Compose.

Python and Node are not required on the host for the Docker-based run path.

## Quick start — Windows PowerShell

From the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\infra\scripts\init-env.ps1
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8010/system/health
Invoke-RestMethod http://localhost:8010/system/ready
Invoke-RestMethod http://localhost:8010/v1/chains
Start-Process http://localhost:3000
```

The initializer creates a local `.env` containing cryptographically random secrets and refuses to overwrite an existing file. Keep `.env` private; it is ignored by Git. Rotate local secrets intentionally with `-Force` only after planning how persistent database credentials will be changed.

## Quick start — Linux / macOS

```bash
cp .env.example .env
# Replace the empty secret values with long random values before starting services.
docker compose up --build -d
docker compose ps
curl -fsS http://localhost:8010/system/health
curl -fsS http://localhost:8010/system/ready
curl -fsS http://localhost:8010/v1/chains
```

## Local URLs

- Frontend: <http://localhost:3000>
- API: <http://localhost:8010>
- API liveness: <http://localhost:8010/system/health>
- API readiness (PostgreSQL + Neo4j + Valkey): <http://localhost:8010/system/ready>
- Supported chains: <http://localhost:8010/v1/chains>
- OpenAPI: <http://localhost:8010/openapi.json>
- Interactive API docs in development: <http://localhost:8010/docs>

Database ports are not published to the host. Only the frontend and API are bound to loopback interfaces by default.

## Wallet screening API

`GET /v1/chains` lists enabled chains. The first build enables Ethereum Mainnet (`chain_id=1`).

`POST /v1/screening/wallet` accepts an EVM address and writes an audit record:

```json
{
  "chain_id": 1,
  "address": "0x0000000000000000000000000000000000000000"
}
```

The response distinguishes `OFFICIAL_SANCTIONS_MATCH` from `NO_KNOWN_MATCH` and returns matched source, jurisdiction, entity and snapshot version when a direct match exists. `NO_KNOWN_MATCH` is not a clean-wallet conclusion. Before any sanctions snapshots are imported, the response explicitly reports zero active official snapshots and warns that the result is unverified. This phase performs exact direct-address matching only; it does not check transaction exposure, ownership, graph proximity or legal status.

## Operations

```powershell
# View logs
docker compose logs -f --tail=200

# Stop services; persistent database volumes remain
docker compose down

# WARNING: destructive — also deletes local database data
docker compose down --volumes
```

## Development checks

Backend:

```powershell
Set-Location .\backend
python -m pip install -e ".[dev]"
python -m pytest -q
ruff check app tests
mypy app
```

Frontend (after Node 22+ is installed):

```powershell
Set-Location .\frontend
npm install
npm run lint
npm run typecheck
npm run build
```

A committed frontend npm lockfile is still a Phase 0 gate. Until it is generated and committed, the frontend's direct dependencies are exact-pinned but the transitive dependency graph is not fully reproducible.

## Repository map

```text
backend/                 FastAPI application and tests
frontend/                Next.js application shell
infra/scripts/            Local environment bootstrap
infra/backup/             Backup/restore runbooks and scripts (later phase)
docs/adr/                 Architecture decisions
docs/security/            Threat model and security notes
docs/progress/             Honest phase status and verification record
```

## Data sources and coverage

The Ethereum USDT issuer-status adapter uses a configured Ethereum JSON-RPC endpoint for a read-only `eth_call`; the result is pinned to and records the Ethereum block number queried. Standard JSON-RPC does not guarantee full historical address activity. Historical coverage requires an indexer or an explicitly configured provider; each connector must disclose freshness, limits, terms and provider visibility. No full-chain sync is required for the portfolio demo.

## Security posture

The Phase 0 stack binds published ports to localhost, keeps data stores off host-published ports, separates edge and data networks, generates local secrets, caps service resources and runs the API/frontend as non-root users. These controls are an initial baseline, not a security certification or penetration test. Tenant isolation, authentication, authorization, audit immutability, dependency scanning, image scanning and backup/restore verification remain required later gates.

## License

The application license decision is pending a complete dependency and distribution review. Neo4j Community is provided as a separate container; review the exact edition/license obligations before redistributing the stack. See `THIRD_PARTY_NOTICES.md`.

## Roadmap

1. Phase 0 — Foundation, health/readiness, Compose and CI.
2. Phase 1 — Ethereum Mainnet direct-address screening and audit trail.
3. Phase 2A — TRON Mainnet registry and read-only USDT blacklist-status check.
4. Phase 2B — Ethereum Mainnet read-only USDT blacklist-status check with chain-ID verification and block-pinned audit history.
5. Phase 3 — Official sanctions feed connectors, versioned snapshots, provenance and import validation.
6. Phase 4 — EVM activity ingestion, transfer decoding and reorg handling.
7. Phase 5 — Evidence-backed bounded graph investigation up to seven hops.
8. Phase 6 — Grey findings, cases, evidence, audit and reports.
9. Phase 7 — Identity, tenant model, RBAC and isolation tests.
10. Phase 8 — Bridge correlation and additional EVM networks.
11. Phase 9 — Optional read-only AI investigation assistant and production hardening.

See `docs/progress/PHASE_STATUS.md` for implementation and test status. No feature is considered complete based on UI alone.


## TRON USDT issuer-status check

The application includes a read-only TRON mainnet check at `POST /v1/screening/tron-usdt-freeze`. It calls `getBlackListStatus(address)` on Tether's official TRC20 USDT contract through a TRON full-node constant-contract endpoint. No transaction is signed or broadcast. Set `TRON_RPC_URL` to a trusted TRON full node or provider; `TRON_API_KEY` is optional and depends on the provider. Provider failures return HTTP 503 and are never treated as a clear result. The response describes only the USDT contract's blacklist state on TRON, not sanctions status or other assets/networks.

The TRON numeric value in `supported_chains.chain_id` is an internal registry identifier for compatibility with the current schema; it is not presented as an EVM chain ID.


## Ethereum USDT issuer-status check

`POST /v1/screening/ethereum-usdt-freeze` accepts `{ "address": "0x..." }` and performs a read-only Ethereum JSON-RPC `eth_call` using Tether USDT's `isBlackListed(address)` view function. The adapter first reads `eth_blockNumber`, then queries the contract at that exact block and stores the block number with the audit record. Set `ETHEREUM_RPC_URL` to a trusted Ethereum Mainnet JSON-RPC endpoint; the default is a public endpoint and may be rate-limited or unavailable. Provider or contract-call failures return HTTP 503 and are never treated as `NOT_BLACKLISTED`. This result applies only to USDT on Ethereum and is not sanctions clearance.
