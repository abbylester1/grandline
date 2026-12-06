# Integrations

- `grandline_ens/`: namehash + ENSIP-15 normalization, live reader (JSON-RPC `eth_call` against the ENS registry/resolver), captain verification (name must resolve to the wallet), agent identity records (ENSIP-26 `agent-context`, `agent-endpoint[web]`, ENSIP-25 key builder, namespaced `grandline.*`) and discovery with spoof guards.
- `grandline_hedera/`: mirror-node verification, revenue/cost ledger with HashScan links, `AgentEconomy` (deterministic spend policy, pay then verify then book) and `InsightSeller` (invoice, verify external counterparty, replay protection).

`pip install -e . && pytest`. Both run on in-memory fakes today; live accounts, names and RPC are configured through environment variables (see the root README).
