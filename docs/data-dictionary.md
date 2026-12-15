# Data Dictionary — Initial Principles

Phase 1 introduces the supported-chain registry, sanctions source/snapshot records, sanctioned entities, sanctioned wallet identifiers and wallet screening audit records. Identity, tenant and case entities remain later phases.

| Concept | Meaning | Required provenance |
|---|---|---|
| Tenant | Organization-level security boundary | Tenant ID, creation time, status |
| Wallet address | Public address scoped to a chain/network | Chain ID, normalized address, original display form, source entry ID |
| Sanctions snapshot | Versioned imported record set for an official source | Source ID, version, imported/effective time, SHA-256 where supplied, record count and lifecycle status |
| Finding | Investigative observation, not a legal conclusion | Rule version, source IDs, evidence references, creation time |
| Evidence path | Ordered sequence of transactions/relationships | Transaction hashes, edge direction, hop count, chain IDs, timestamps |
| Risk | Rule-derived risk assessment | Rule version and contributing factors |
| Confidence | Strength/quality of supporting evidence | Attribution method, data completeness and ambiguity factors |
| Wallet screening audit | A recorded direct-address screening operation | Chain ID, original/normalized address, result, checked Snapshot IDs, timestamp, engine version |
| Legal/compliance status | Human workflow status | Reviewer, decision, reason, timestamp |

`Risk`, `Confidence` and `Legal/Compliance Status` must remain independent fields. `NO_KNOWN_MATCH` means only that no supported match was found in the sources and data coverage actually checked; it does not mean a wallet is clean.


## `usdt_freeze_checks` additions in Phase 2B

- `chain_key`: `ethereum-mainnet` or `tron-mainnet`.
- `block_number`: nullable Ethereum block number used for the read-only `eth_call`; TRON checks leave this field null.
- `status_code`: completed contract result (`BLACKLISTED` or `NOT_BLACKLISTED`). Failed provider/contract calls are not inserted as successful status results.
