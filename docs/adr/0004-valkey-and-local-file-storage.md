# ADR 0004: Valkey and Local File Storage Supersede Earlier PRD Defaults

- Status: Accepted
- Date: 2026-12-11

## Context

The original PRD diagram and draft Compose example name Redis and MinIO. The later, more implementation-specific Master Implementation Prompt selects Valkey and a local filesystem storage adapter for the initial MVP.

## Decision

For the initial portfolio deployment:

1. Use Valkey as the cache/task-broker backend.
2. Keep the broker behind an application abstraction (`TaskBroker`).
3. Use a local file storage adapter on a persistent Docker volume for the MVP; do not require MinIO.
4. Keep the original PRD unchanged for historical traceability. This ADR and the updated architecture document are the operative implementation decision.

## Consequences

- The project does not require a Redis or MinIO container for Phase 0.
- The API uses the Redis wire-protocol client to communicate with Valkey; this is a protocol compatibility choice, not a decision to deploy Redis.
- A future S3-compatible backend can be added behind the storage interface.
