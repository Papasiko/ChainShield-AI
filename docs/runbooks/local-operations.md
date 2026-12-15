# Local Operations Runbook

## Bootstrap

On Windows PowerShell, create `.env` once:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\infra\scripts\init-env.ps1
```

Then build and start the local services:

```powershell
docker compose up --build -d
docker compose ps
```

## Health checks

```powershell
Invoke-RestMethod http://localhost:8010/system/health
Invoke-RestMethod http://localhost:8010/system/ready
```

`/system/health` confirms the API process is responding. `/system/ready` checks PostgreSQL, Neo4j and Valkey; it returns HTTP 503 while any dependency is unavailable. `GET /v1/chains` lists supported networks. `POST /v1/screening/wallet` performs an exact direct-address check against active official sanctions snapshots loaded into PostgreSQL.

## Logs and shutdown

```powershell
docker compose logs -f --tail=200 api
docker compose logs -f --tail=200 postgres neo4j valkey
docker compose down
```

`docker compose down` keeps named volumes. `docker compose down --volumes` permanently deletes the local database and broker volumes; use only when intentionally resetting the local environment.

## Backup status

Automated, tested backup/restore is not part of Phase 0. Do not treat a filesystem copy of a live database volume as a consistent backup. A versioned backup/restore runbook and tested scripts are required before Phase 8 release hardening.
