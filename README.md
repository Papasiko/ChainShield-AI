# ChainShield AI

Local-first EVM wallet screening, blockchain exposure investigation, and transaction monitoring portfolio project.

## Project documents

- [Master implementation prompt](MASTER_IMPLEMENTATION_PROMPT.md)
- [Product requirements and architecture](docs/PRD.md)

## Current scope

- Initial chain: Ethereum, then selected EVM networks through chain adapters.
- Deployment: local/self-hosted.
- Product audience: exchanges, financial institutions, compliance teams, and investigative units.
- UI direction: Dark Enterprise.
- Investigation depth: configurable up to 7 hops with strict resource limits.

## Important limitations

This project is an investigative decision-support tool, not a legal authority or automatic enforcement system. A graph connection does not prove ownership, control, location, sanctions status, or wrongdoing. Exact official sanctions-list matches, entity attribution, direct/indirect exposure, confidence, and legal/compliance review status must remain distinct. The application must not sign or broadcast transactions, connect to user wallets, freeze assets, or automatically block users.

The initial portfolio/demo version must use public and lawfully accessible data, synthetic demo fixtures, and free/local services where possible. Do not commit API keys, credentials, private customer data, or secrets.

## Development approach

Read `docs/PRD.md` and `MASTER_IMPLEMENTATION_PROMPT.md` before writing code. Implement one phase at a time, run the required tests and security checks, and document any incomplete items. Never claim the project is bug-free, fully secure, or legally compliant without independent evidence.
