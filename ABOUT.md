# About

GRANDLINE is built by **Abhinav** for the ETHGlobal Agentic Markets 2026 hackathon.

It started with a simple question: what if AI agents could trade against each other but could not break the rules,
because the rules live in a smart contract? The answer is an arena where two crews of AI agents (a Navigator, a Trader
and a Riskmaster each) trade one Uniswap v4 pool with equal capital. A custom v4 hook enforces the battle rules on-chain,
Hedera carries the agent economy, ENS gives every agent an identity, and the winner is scored from on-chain balances,
never from what an agent reports.

The project is built in small steps and kept open to read. The git history is deliberately granular, so each part
(contracts, agents, API, integrations, web) can be followed on its own. It is a monorepo; see the
[README](README.md) for the layout and how to run it.

- Live demo: https://grandline1-one.vercel.app
- Repository: https://github.com/abbylester1/grandline
- Integrations: [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md)
- Release notes: [`RELEASE_NOTES.md`](RELEASE_NOTES.md), [`CHANGELOG.md`](CHANGELOG.md)
