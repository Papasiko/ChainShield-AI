# ChainShield AI Architecture (Phase 1 baseline)

## Architecture style

The MVP uses a modular monolith for the HTTP API and independently deployable workers for asynchronous ingestion and investigation. Module boundaries are enforced in code; separate microservices are not introduced before operational evidence requires them.

## Runtime services

| Service | Responsibility | Phase 1 status |
|---|---|---|
| Next.js frontend | Dark Enterprise operator workspace | Overview and direct wallet screening form implemented |
| FastAPI API | HTTP API, system health/readiness and screening | Chain registry and exact direct-address screening endpoints implemented |
| PostgreSQL | Screening audit history, source snapshots, sanctioned entities and address identifiers | Initial screening schema and Ethereum Mainnet seed implemented; no official source records loaded |
| Neo4j Community | Rebuildable graph projection | Container defined; projection not yet implemented |
| Valkey | Cache, task broker, distributed locks | Container defined; queue integration not yet implemented |
| Local file storage | Evidence and export files behind an adapter | Decision recorded; adapter not yet implemented |

## Data ownership

- PostgreSQL is the system of record for business and tenant data.
- Neo4j is a derived graph projection. It must be rebuildable from authoritative records and source evidence.
- Valkey is ephemeral/operational state, never the authority for sanctions decisions or case evidence.
- Files are stored through a storage interface; file metadata, hash, tenant scope and provenance belong in PostgreSQL.

## Network boundaries

The frontend and API share the `edge` network. The API and data stores share the `data` network. The data network is internal and only the API joins it. Only the frontend and API publish loopback-bound host ports. Database ports are not published.

## Trust and decision boundaries

Sanctions matching and risk rules are deterministic and source-backed. AI, if added in a later phase, may summarize evidence but cannot create authoritative matches, decide legal status, or trigger enforcement actions.

## Resource budget

The Compose defaults target a developer workstation with 16 GB RAM. Neo4j is intentionally memory-capped. These are local development limits, not production capacity claims.
