# ADR 0002: PostgreSQL Source of Truth and Neo4j Projection

- Status: Accepted
- Date: 2026-12-11

## Context

The product needs transactional tenant records and graph traversal. A single graph database should not become the authority for cases, evidence and human decisions.

## Decision

PostgreSQL is authoritative for users, tenants, policies, source snapshots, findings, cases, evidence metadata and decisions. Neo4j stores a derived graph projection that can be rebuilt. Valkey stores operational state only.

## Consequences

- Every graph edge used as evidence must map back to durable source records.
- Projection version and rebuild procedures must be documented.
- Cache/queue data cannot be used as legal or sanctions evidence.
