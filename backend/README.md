# ChainShield API

The FastAPI service is the system API boundary. Phase 1 includes service health/readiness, PostgreSQL schema bootstrap, an Ethereum Mainnet registry, exact EVM direct-address screening, screening audit history, and read-only Ethereum/TRON USDT issuer-status adapters. Official sanctions feeds are not yet imported; see the root README and phase status for the current limits.

## Local test

```powershell
python -m pip install -e ".[dev]"
python -m pytest -q
```

## Container

The repository root Docker Compose file builds this service and runs it as an unprivileged user.

Ethereum USDT checks use `ETHEREUM_RPC_URL` (default public Ethereum Mainnet JSON-RPC) and pin each `eth_call` to a recorded block number. TRON checks use `TRON_RPC_URL` and optional `TRON_API_KEY`. Both adapters are read-only.
