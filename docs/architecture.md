# Architecture and Current Implementation

## Architecture style

The API is a modular FastAPI application. Domain boundaries are kept inside the codebase so the project can stay straightforward to run and test. Separate worker processes can be introduced when background ingestion or investigation jobs need them; they are not part of the current runtime.

## Runtime services

| Service | Current role | Implementation status |
|---|---|---|
| Next.js frontend | Local operator workspace for wallet screening and USDT issuer-status checks | Implemented |
| FastAPI API | Health/readiness, chain registry, direct wallet screening, and Ethereum/TRON USDT checks | Implemented |
| PostgreSQL | Sanctions sources and snapshots, entities, wallet identifiers, and screening audit records | Implemented for current screening workflows |
| Neo4j Community | Intended graph projection store | Container is available; graph projection and traversal are not implemented |
| Valkey | Intended cache and task-broker backend | Container is available; queue integration is not implemented |
| Local file storage | Planned storage for evidence and exports | Architecture decision is recorded; application adapter is not implemented |

The enabled-chain registry includes Ethereum Mainnet and TRON Mainnet. Direct wallet screening currently accepts EVM addresses; the TRON integration is limited to the separate USDT contract blacklist check.

## Data ownership

- PostgreSQL is the source of truth for the sanctions data and screening records currently implemented.
- Neo4j is reserved for a derived graph projection. It must be rebuildable from authoritative records and source evidence if that feature is added.
- Valkey is intended for operational state such as caching and task coordination. It is not a source of sanctions evidence.
- Evidence and export files are intended to use a storage interface. Their metadata, hashes, scope, and provenance should remain in PostgreSQL.

## Network boundaries

The frontend and API share the edge network. The API and data stores share the internal data network. Only the frontend and API publish loopback-bound host ports by default; database ports are not published to the host.

## Trust and decision boundaries

Sanctions matching is deterministic and tied to imported source records. A direct match is not, by itself, a legal decision. A no-match result only describes the active data checked by the current instance. The USDT checks report the status returned by the relevant token contract; they are separate from sanctions screening.

AI may be considered later for summarizing evidence, but it must not create authoritative matches, determine legal status, or trigger enforcement actions.

## Local resource target

The Docker Compose defaults are intended for a developer workstation, with 16 GB of RAM as a practical starting point. Neo4j is memory-capped. These settings are local-development defaults, not production capacity claims.
