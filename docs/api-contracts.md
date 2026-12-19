# API Reference

Base URL: `http://localhost:8010`

The API exposes health checks, the enabled-chain registry, direct EVM wallet screening, and read-only USDT blacklist checks for Ethereum and TRON.

## `GET /system/health`

Checks whether the API process is responding. It does not query the databases or expose connection details.

## `GET /system/ready`

Checks PostgreSQL, Neo4j, and Valkey. Returns HTTP 200 when all three dependencies are reachable and HTTP 503 otherwise.

## `GET /v1/chains`

Returns the enabled chain configurations stored in PostgreSQL. The current registry includes:

- Ethereum Mainnet — chain ID `1`
- TRON Mainnet — chain ID `728126428`

The presence of a network in this registry does not mean every screening feature supports it. The direct wallet-screening endpoint currently supports EVM addresses only.

## `POST /v1/screening/wallet`

Example request:

```json
{
  "chain_id": 1,
  "address": "0x0000000000000000000000000000000000000000"
}
```

The endpoint validates the EVM address, normalizes it to lowercase for exact lookup, checks active records from enabled official sanctions sources, and writes an audit record to PostgreSQL.

A match response includes the available source name and code, jurisdiction, snapshot version and SHA-256, official source URL, entity details, source entry ID, and import timestamp. Coverage reports the active official snapshots containing address identifiers for the requested chain.

Possible `result` values:

- `OFFICIAL_SANCTIONS_MATCH`: an exact address match was found in an active official snapshot.
- `NO_KNOWN_MATCH`: no exact match was found in the active official snapshots checked by this instance.

`NO_KNOWN_MATCH` is not a clean-wallet determination. If no applicable official snapshot is active, the response reports zero loaded snapshots and explains that the result is not verified against an active source.

This endpoint does not inspect transaction history, identify wallet owners, calculate indirect exposure, traverse a graph, assign a risk score, or make legal determinations.

## `POST /v1/screening/tron-usdt-freeze`

Accepts a TRON Base58Check address:

```json
{
  "address": "T..."
}
```

The API makes a read-only `getBlackListStatus(address)` call to Tether's official TRC20 USDT contract. The response includes the contract status, check time, contract address, official source, and TRONSCAN link.

Possible status values are `BLACKLISTED` and `NOT_BLACKLISTED`. Provider or contract-call failures return HTTP 503 and must not be interpreted as a clear result. This check is about USDT on TRON; it is not a sanctions-screening result.

## `POST /v1/screening/ethereum-usdt-freeze`

Accepts an Ethereum address:

```json
{
  "address": "0x..."
}
```

The API verifies that the RPC endpoint is connected to Ethereum Mainnet, then makes a read-only `eth_call` to Tether's official USDT contract using `isBlackListed(address)`. The call is pinned to the block number returned by `eth_blockNumber`; that block number is included in the response and audit record.

Possible status values are `BLACKLISTED` and `NOT_BLACKLISTED`. RPC errors, malformed return data, and contract-call failures return HTTP 503. They are never converted into `NOT_BLACKLISTED`.

This check applies only to USDT on Ethereum. It is separate from sanctions screening and says nothing about other assets or networks.

## OFAC SDN data

The backend includes an ingestion workflow for the official OFAC SDN XML source. It verifies the downloaded file's SHA-256 hash, parses the XML as a stream, validates the extracted records, imports them transactionally, and keeps versioned snapshots that an operator activates explicitly.

The active snapshot in the development database is not included in a fresh clone. A new installation must run the ingestion and activation workflow before the wallet-screening endpoint can match against those records.

## API documentation

The OpenAPI schema is available at `/openapi.json`. Interactive documentation is available at `/docs` when the application is not running in production mode.
