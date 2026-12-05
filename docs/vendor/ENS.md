# ENS agent identity reference (fetched from docs.ens.domains llms-full.txt)

## ENSIP-25: AI Agent Registry ENS Name Verification
Text record key: `agent-registration[<registry>][<agentId>]` (registry is an ERC-7930 style address, for example an ERC-8004 registry). Setting the record lets the name owner confirm the name is linked to that registry entry.

## ENSIP-26: Agent Text Records
- `agent-context`: entry point text describing the agent and how to interact (may reference registries or endpoints).
- `agent-endpoint[<protocol>]` with protocol such as `mcp`, `a2a`, `web` (aligned with ERC-8004 services).
- Discovery: read `agent-context` via ENSIP-5 text(); optionally read `agent-endpoint[...]`. If `agent-context` is absent, there is no agent context.

## Proposed GRANDLINE records (per agent subname, e.g. navigator.<crew>.<parent>.eth)
`agent-context` (role, crew, battle), `agent-endpoint[web]` (agent profile URL), plus app-defined records such as `grandline.role` and `grandline.hedera` (Hedera account id). Mark custom keys clearly as app-specific.

Status of ENSIP-25/26 (draft or final) not confirmed from the page text; check before claiming standards compliance. Subnames: remember offchain/wildcard subnames are not discoverable by indexers, so register them onchain for discovery.
