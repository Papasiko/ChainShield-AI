# ADR 0003: Local-First Deployment

- Status: Accepted
- Date: 2026-12-11

## Context

The portfolio edition must be demonstrable without mandatory paid cloud services and should keep operational data under the operator's control.

## Decision

Provide a Docker Compose deployment with local PostgreSQL, Neo4j and Valkey. Only the frontend and API are published to loopback host interfaces by default. RPC integrations remain optional and must disclose provider visibility and rate limits.

## Consequences

- Local setup is self-contained after container images and packages are available.
- Local hardware and disk limits still apply.
- Public RPC/indexer access is not equivalent to a locally hosted archive node.
