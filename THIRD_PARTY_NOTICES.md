# Third-Party Notices

Phase 0 uses the following direct runtime components. License and transitive dependency reports must be generated from the final resolved lockfiles before public release.

| Component | License (upstream declaration) | Use |
|---|---|---|
| FastAPI | MIT | HTTP API |
| Uvicorn | BSD-3-Clause | ASGI server |
| Pydantic Settings | MIT | Configuration |
| asyncpg | Apache-2.0 | PostgreSQL driver |
| Neo4j Python Driver | Apache-2.0 AND Python-2.0 | Neo4j connectivity |
| redis-py | MIT | Valkey-compatible RESP client |
| Next.js | MIT | Frontend framework |
| React | MIT | UI library |
| PostgreSQL container | PostgreSQL License | Relational database |
| Neo4j Community container | GPL-3.0 (verify exact distribution terms before redistribution) | Graph database |
| Valkey container | BSD-3-Clause | Cache/task broker |

This table is not a complete SBOM and is not legal advice. Generate an SBOM and license inventory from resolved dependencies and the exact container images prior to release.
