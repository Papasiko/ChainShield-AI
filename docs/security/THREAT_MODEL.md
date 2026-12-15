# Threat Model — Initial Baseline

## Assets

- Tenant data, case notes, reports and evidence.
- User credentials, session material and application secrets.
- Sanctions snapshots, source provenance and ruleset versions.
- RPC/provider configuration and operational logs.

## Trust boundaries

- Browser to frontend/API edge.
- API to PostgreSQL, Neo4j and Valkey data network.
- API/workers to public RPC and official sanctions sources.
- Local operator to host filesystem and Docker daemon.

## Initial threats and controls

| Threat | Initial control | Remaining work |
|---|---|---|
| Database exposure on host interfaces | No DB port publishing; internal data network | Validate with Docker network inspection |
| Weak/default credentials | Cryptographic `.env` initializer; required Compose variables | Add secret rotation workflow |
| Secret commit | `.gitignore`; generated local `.env` | Add Gitleaks to CI |
| Dependency outage | Readiness endpoint and bounded connection timeouts | Add circuit breakers and worker retry policy |
| Tenant data leakage | Tenant-private data ownership principle | Implement RBAC, database constraints and IDOR tests in the identity/RBAC phase |
| False sanctions attribution | Exact match and exposure labels kept distinct | Implement source-backed fixtures and independent review |
| RPC data leakage / provider logging | Local-first design and documented provider visibility | Add explicit provider consent/configuration controls |
| Prompt/LLM abuse | AI postponed; read-only later-phase policy | Add threat analysis before AI phase |

## Non-goals

This document is not a penetration test, certification or proof that the system is secure. Production use requires independent security review and threat-model updates as features are added.
