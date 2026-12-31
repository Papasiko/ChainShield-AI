# ChainShield AI

ChainShield AI is a local-first project for screening blockchain wallet addresses against official sanctions data.

It currently supports direct EVM address screening, with an OFAC SDN ingestion pipeline that imports, validates, and versions sanctions records. When an address matches, the API returns information about the source and snapshot behind that result, so the finding can be traced back to the data it came from.

The project also includes read-only USDT blacklist checks for Ethereum and TRON.

ChainShield AI is still under active development. Its optional Ethereum indexer processes blocks from a configured starting point; it is not a complete historical blockchain archive. The project does not prove wallet ownership or make legal decisions. A missing sanctions match should never be treated as proof that an address is safe.

## Current status

The current implementation includes:

- Ethereum Mainnet and TRON Mainnet in the supported-chain registry.
- Direct wallet-address screening for EVM networks.
- An OFAC SDN XML ingestion pipeline.
- SHA256 verification and versioned sanctions snapshots.
- Transactional imports and explicit snapshot activation.
- Source and entity attribution in screening results.
- Read-only USDT blacklist checks on Ethereum and TRON.
- Optional Ethereum Mainnet block and transaction ingestion.
- Block-hash tracking and bounded reorganization recovery.
- Transaction, receipt, log, and ERC-20 Transfer event storage.
- Read-only APIs for ingestion status and indexed transactions.
- Dashboard panel for ingestion metrics and recent transactions.
- PostgreSQL audit records for screening requests.
- A local development environment managed with Docker Compose.

The development database currently contains an active OFAC SDN snapshot with 19,635 records and 124 Ethereum wallet-identifier records representing 123 unique normalized addresses.

That snapshot is data in the current development database; it is not bundled into a fresh installation. A new database needs to go through the OFAC ingestion and activation workflow before sanctions records are available for screening.

## What screening results mean

The wallet screening API returns one of two primary results:

- `OFFICIAL_SANCTIONS_MATCH`: a direct address match was found in an active snapshot from an enabled official sanctions source.
- `NO_KNOWN_MATCH`: no direct match was found in the active sources checked by the application.

Both results need context.

A match should be reviewed against the underlying source record and the applicable jurisdiction. Likewise, `NO_KNOWN_MATCH` does not mean that a wallet is clean or free from risk. It describes only what the available data found at the time of the check.

The current implementation performs exact direct-address matching. Transaction exposure analysis and graph-based investigations are separate areas of planned work.

## Technology

| Component | Technology |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript |
| Backend | Python 3.12, FastAPI |
| Database | PostgreSQL 16 |
| Graph database | Neo4j Community 5.26 |
| Cache and coordination | Valkey 9 (service available; application queue integration is not implemented) |
| File storage | Not implemented; evidence and export storage remain planned |
| Development environment | Docker Compose |

The backend is organized as a modular monolith. Valkey is deployed as a service, but application-level queue integration remains planned. A local file-storage adapter is also planned and is not part of the current runtime. See `docs/adr/0004-valkey-and-local-file-storage.md`.

## Requirements

- Windows 11 with Docker Desktop and WSL2, or Linux with Docker Engine and the Compose plugin.
- Internet access for the initial image and package downloads.
- 16 GB RAM recommended for local development.

The Docker-based setup does not require Python or Node.js to be installed on the host.

## Getting started

### Windows PowerShell

Run these commands from the repository root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\infra\scripts\init-env.ps1
docker compose up --build -d
docker compose ps

Invoke-RestMethod http://localhost:8010/system/health
Invoke-RestMethod http://localhost:8010/system/ready
Invoke-RestMethod http://localhost:8010/v1/chains

Start-Process http://localhost:3000
```

The initialization script creates a local `.env` file with randomly generated secrets and will not overwrite an existing file. Keep `.env` private; it is excluded from Git.

### Linux and macOS

Create the environment file and replace its empty secret values with strong random values before starting the services:

```bash
cp .env.example .env
```

Then run:

```bash
docker compose up --build -d
docker compose ps

curl -fsS http://localhost:8010/system/health
curl -fsS http://localhost:8010/system/ready
curl -fsS http://localhost:8010/v1/chains
```

## Local services

| Service | Address |
|---|---|
| Frontend | http://localhost:3000 |
| API | http://localhost:8010 |
| Health check | http://localhost:8010/system/health |
| Readiness check | http://localhost:8010/system/ready |
| Supported chains | http://localhost:8010/v1/chains |
| OpenAPI schema | http://localhost:8010/openapi.json |
| Interactive API docs | http://localhost:8010/docs |

The application ports are bound to localhost by default. Database ports are not published to the host.

## Wallet screening

The supported-chain registry is available through `GET /v1/chains`.

Direct wallet screening is available through `POST /v1/screening/wallet`. For example:

```json
{
  "chain_id": 1,
  "address": "0x0000000000000000000000000000000000000000"
}
```

The endpoint checks the supplied EVM address against active records from enabled official sanctions sources.

When a match is found, the response includes available source details, jurisdiction, entity information, source version, and snapshot provenance. Screening requests are also recorded in PostgreSQL.

The endpoint currently supports EVM addresses. It does not check transaction history, establish wallet ownership, calculate indirect exposure, or inspect graph relationships.

## OFAC SDN data

ChainShield AI does not bundle sanctions records with a fresh installation. Each installation must download and import the official OFAC SDN publication before sanctions screening can use those records.

The importer downloads the official SDN XML file, verifies its SHA256 hash, validates the publication, and imports the records into PostgreSQL. Each import creates a versioned snapshot. Only an activated snapshot is used for screening.

### Requirements

- Docker Compose services must be running.
- The API container must be built from the current repository version.
- The API container must have internet access to download the official OFAC publication.

### Windows PowerShell

Run these commands from the repository root.

First, validate the downloaded publication without changing the database:

```powershell
docker compose exec api python -m app.scripts.import_ofac --dry-run
```

Review the validation report. If validation succeeds, import the records and activate the snapshot:

```powershell
docker compose exec api python -m app.scripts.import_ofac --activate
```

### Linux and macOS

Run the equivalent commands from the repository root:

```bash
docker compose exec api python -m app.scripts.import_ofac --dry-run
```

After successful validation:

```bash
docker compose exec api python -m app.scripts.import_ofac --activate
```

### Import behavior

- `--dry-run` downloads and validates the publication without making database changes.
- Running the command without options downloads, validates, and stages a snapshot without activating it.
- `--activate` downloads and validates the publication, stages the snapshot, and activates it after a successful import.

The command reports the snapshot ID, status, publication version, record count, and supported wallet identifier counts.

A successful activation makes the imported snapshot available to the wallet screening service. Importing a newer publication creates a new versioned snapshot; the previous active snapshot is retained according to the importer's snapshot lifecycle.

If the download, integrity check, validation, or database import fails, review the reported error before retrying. Do not treat a failed import as a successful sanctions-data update.

## Ethereum data ingestion

Ethereum Mainnet ingestion is optional and disabled by default.

When enabled, the background worker processes confirmed blocks, stores transactions and receipts, records logs, decodes ERC-20 Transfer events, and performs bounded reorganization recovery.

Configure `ETHEREUM_INGESTION_ENABLED=true` in the repository root `.env` file to enable the worker. The starting block, polling interval, confirmation depth, maximum reorganization depth, and RPC provider are configurable.

### Read-only API

`GET /v1/ethereum/ingestion/status` returns ingestion configuration and aggregate counts for blocks, processed blocks, transactions, receipts, logs, and token transfers.

`GET /v1/ethereum/transactions` returns locally indexed transactions, newest blocks first. It supports `limit` (1 to 100), `offset`, and an optional `address` filter matching sender or recipient.

Examples:

```text
GET /v1/ethereum/ingestion/status
GET /v1/ethereum/transactions?limit=20&offset=0
```

Ethereum integer values are returned as decimal strings to preserve precision. These endpoints expose locally stored data; they do not retrieve complete historical activity from an external explorer.

## USDT blacklist checks

These endpoints query the blacklist status exposed by the relevant Tether USDT contract. They are read-only checks and do not submit blockchain transactions.

### Ethereum

Endpoint: `POST /v1/screening/ethereum-usdt-freeze`

The adapter uses Ethereum JSON-RPC and calls the USDT contract's `isBlackListed(address)` view function. It reads the current block number first, then performs the contract query at that block. The block number is stored with the audit record.

Set `ETHEREUM_RPC_URL` to a trusted Ethereum Mainnet JSON-RPC provider. The default public endpoint may be rate-limited or unavailable.

Provider and contract-call failures return HTTP 503. They are not treated as a successful clear result.

### TRON

Endpoint: `POST /v1/screening/tron-usdt-freeze`

The adapter calls `getBlackListStatus(address)` on Tether's official TRC20 USDT contract through a TRON full-node constant-contract endpoint.

Set `TRON_RPC_URL` to a trusted TRON full node or provider. `TRON_API_KEY` is optional and depends on the provider.

Provider failures return HTTP 503 and are not interpreted as a clear result.

These checks describe the blacklist status of USDT on the selected network only. They do not establish sanctions clearance or say anything about other assets.

The TRON value stored in `supported_chains.chain_id` is an internal registry identifier, not an EVM chain ID.

## Data coverage and limitations

The optional Ethereum ingestion worker indexes Ethereum Mainnet blocks from its configured starting block forward. It does not automatically backfill earlier blocks or create a complete historical archive.

Available coverage depends on the configured starting block, worker uptime, RPC provider availability, confirmation depth, and reorganization recovery limits. Address activity before the first indexed block is not available through these endpoints.

The API exposes only data stored by this local ingestion pipeline. It does not infer wallet ownership or calculate indirect exposure. Review RPC provider coverage, freshness, limitations, and terms before relying on indexed data.
## Running tests

From the repository root, install the backend development dependencies and run the test suite:

```powershell
Set-Location .\backend
python -m pip install -e ".[dev]"
python -m pytest -q
```

Additional backend checks:

```powershell
ruff check app tests
mypy app
```

For the frontend:

```powershell
Set-Location .\frontend
npm ci
npm run lint
npm run typecheck
npm run build
```

The frontend lockfile is committed. Use `npm ci` instead of `npm install` when you want to install the exact dependency versions recorded in the repository.

## Project structure

```text
backend/
    FastAPI application
    Domain services
    Database layer
    Sanctions ingestion
    Automated tests

frontend/
    Next.js application

infra/
    Docker Compose
    Environment initialization scripts

docs/
    Architecture decisions
    Security documentation
    Progress and implementation notes
```

## Security notes

The local development setup includes a number of basic safeguards:

- Application ports are bound to localhost.
- Database services are not exposed through host-published ports.
- Edge and data networks are separated.
- Local secrets are generated during initialization.
- Service resource limits are configured.
- The API and frontend run as non-root users.

These measures are a starting point for local development, not a security certification or a substitute for a security review.

Authentication, authorization, tenant isolation, stronger audit protections, dependency and image scanning, and verified backup and restore procedures still need attention before production use.

## License

The application's license decision is still pending a full review of its dependencies and distribution requirements.

Neo4j Community runs as a separate container. Review the applicable edition and license terms before redistributing the stack.

See `THIRD_PARTY_NOTICES.md`.

## Roadmap

The next areas of work are:

1. PostgreSQL-backed ingestion integration tests and live Ethereum RPC verification.
2. Evidence-backed graph investigations with bounded traversal.
3. Case management, evidence handling, audit history, and reporting.
4. User identity, role-based access control, and tenant isolation.
5. Bridge correlation and support for additional EVM networks.
6. An optional read-only AI investigation assistant.
7. Production hardening and operational testing.

For implementation details and verification records, see `docs/progress/PHASE_STATUS.md`.

A feature is considered implemented only when its backend behavior and relevant tests support it, not simply because it appears in the interface.
