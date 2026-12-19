# ChainShield API

This directory contains the FastAPI service used by the ChainShield AI frontend.

The API currently provides:

- Health and readiness checks.
- An enabled-chain registry for Ethereum Mainnet and TRON Mainnet.
- Exact direct-address screening for EVM wallets against active official sanctions snapshots.
- An OFAC SDN XML ingestion workflow with hash verification, validation, transactional imports, and versioned snapshots.
- Read-only USDT blacklist checks against the official Ethereum and TRON token contracts.
- PostgreSQL audit records for screening requests.

The development database used during implementation contains an activated OFAC SDN snapshot. That data is not shipped with a fresh clone; a new installation must import and activate a source before direct sanctions matches can be returned.

Wallet screening is limited to exact address matches. It does not analyze transaction history, indirect exposure, graph relationships, or wallet ownership. The USDT contract checks are separate from sanctions screening and report only the status returned by the relevant token contract.

## Run tests locally

From this directory, install the project with its development dependencies and run the test suite:

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Docker

The root-level Docker Compose file builds and runs this service as an unprivileged user.

Ethereum USDT checks use `ETHEREUM_RPC_URL` (which defaults to a public Ethereum Mainnet JSON-RPC endpoint) and pin each contract call to a recorded block number. TRON checks use `TRON_RPC_URL` and an optional `TRON_API_KEY`. Both integrations are read-only.
