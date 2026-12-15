# API Contracts — through Phase 2B

Base URL: `http://localhost:8010`

## `GET /system/health`

Liveness check. Does not query databases or reveal connection details.

## `GET /system/ready`

Readiness check against PostgreSQL, Neo4j and Valkey. Returns HTTP 200 only when all dependencies are reachable; otherwise returns HTTP 503.

## `GET /v1/chains`

Lists enabled chain configurations from PostgreSQL. Initial seed: Ethereum Mainnet, chain ID `1`.

## `POST /v1/screening/wallet`

Request:

```json
{
  "chain_id": 1,
  "address": "0x0000000000000000000000000000000000000000"
}
```

The endpoint validates 20-byte EVM address syntax, canonicalizes the address to lowercase for exact lookup, checks active records from sources marked official, and stores an audit row in `wallet_screenings`. Match output contains source code/name, jurisdiction, snapshot version and SHA-256 (when supplied), official source URL, entity metadata, source entry ID and import timestamp. Coverage counts active official snapshots that contain address entries for the requested chain.

Possible `result` values:

- `OFFICIAL_SANCTIONS_MATCH`: an exact address match was found in an active official snapshot.
- `NO_KNOWN_MATCH`: no exact match was found in the active official snapshots loaded into this instance. This is not a clean-wallet determination. If no official snapshots are active, `coverage.official_snapshots_loaded` is `0` and the interpretation explicitly calls the result unverified.

This endpoint does not perform indirect exposure checks, transaction indexing, graph analysis, address ownership attribution, risk scoring or legal determinations.

OpenAPI is served at `/openapi.json`; interactive docs at `/docs` only outside production mode.


## TRON USDT issuer status

`POST /v1/screening/tron-usdt-freeze` accepts `{ "address": "T..." }` and performs a read-only `getBlackListStatus(address)` call against Tether's official TRC20 contract. It returns `BLACKLISTED` or `NOT_BLACKLISTED`, a timestamp, contract address, the official Tether source, and a TRONSCAN explorer link. Provider or contract-call failures return HTTP 503; they must not be interpreted as `NOT_BLACKLISTED`. This result is independent of official sanctions matching.


## Ethereum USDT issuer status

`POST /v1/screening/ethereum-usdt-freeze` accepts `{ "address": "0x..." }` and performs a read-only `eth_call` to Tether's official Ethereum USDT contract using `isBlackListed(address)`. The adapter verifies that `eth_chainId` is `0x1`, then pins the call to the block number returned by `eth_blockNumber`; the response includes `block_number`, contract address, checked timestamp, official source and Etherscan contract link. The audit row stores the queried block number.

Possible status values are `BLACKLISTED` and `NOT_BLACKLISTED`. RPC failures, JSON-RPC errors, malformed return data and contract-call failures return HTTP 503; no failure path is converted to `NOT_BLACKLISTED`. The result applies only to USDT on Ethereum, is not an official sanctions determination, and says nothing about USDT on TRON or any other asset/network.
