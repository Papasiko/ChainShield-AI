# ADR 0004: Valkey Deployment and Deferred File Storage

- Status: Accepted
- Date: 2026-12-24

## Context

The original PRD diagram and draft Compose example name Redis and MinIO. The implementation uses Valkey as a separate service. The current application does not yet include a task-queue integration or an application-level file-storage adapter.

## Decision

For the current local development environment:

1. Deploy Valkey as the cache and future task-coordination service. Application-level queue integration remains deferred.
2. Do not require a separate Redis service. The API can use the Redis wire protocol when Valkey integration is implemented.
3. Defer local file storage until evidence or export workflows need it. No application storage adapter or dedicated persistent file-storage volume is included in the current runtime.
4. Keep the original PRD unchanged for historical traceability. This ADR and the current architecture documentation describe the implementation state.

## Consequences

- The Compose stack includes Valkey, but its presence does not mean background jobs or a task queue are implemented.
- The project does not require a Redis or MinIO container for the current local setup.
- Evidence and export storage remain future work. A local filesystem adapter can be added when those workflows are implemented, with an S3-compatible backend considered later if needed.
