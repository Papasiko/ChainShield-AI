# ADR 0001: Modular Monolith with Independent Workers

- Status: Accepted
- Date: 2026-12-11

## Context

The product spans identity, organizations, EVM ingestion, sanctions, graph investigations, cases, reporting and audit. Premature microservices would multiply deployment, observability and data-consistency costs for a portfolio MVP.

## Decision

Use a modular FastAPI application with explicit domain boundaries and independently runnable worker processes when asynchronous jobs are introduced. Business logic belongs in services, not route handlers.

## Consequences

- One deployable API simplifies local installation and testing.
- Modules can be extracted later behind stable interfaces.
- Cross-module imports must be controlled and reviewed.
- Background work remains separate from request/response handling.
