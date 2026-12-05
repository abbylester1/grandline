# Open questions and decisions

## Decided
- Partners (locked): Hedera, Uniswap v4, ENS. All three must be real, working integrations.
- Repo: GitHub, scaffold = structure + docs only.
- Auth: Privy (login, wallets, signing). Replaces the SIWE idea. Backend verifies Privy access tokens on mutation endpoints.
- Hedera and Uniswap: you will supply the docs; I will build against those rather than from memory.
- Chain: Base Sepolia (verify v4 PoolManager/periphery addresses and tooling before deploying; fall back to Unichain Sepolia or Ethereum Sepolia).

## Open
- LLM provider and market-data provider: undecided. Keep both behind interfaces with mocks.
- Starting capital, token pair, battle duration, max trade size, slippage, drawdown values.
- Price source and valuation timestamp policy for NAV.
- Pool liquidity: who seeds the testnet pool, and are the two tokens custom mocks?
- Per-crew executor wallets and capital custody model (vault per crew vs. shared executor with accounting).
- Privy details: app ID and secret (env only), which login methods, embedded vs external wallets, and whether captains sign anything on-chain themselves or only the executor does.
- Hedera: paid-input provider (self-run mock provider account vs. real service).
- ENS: which network/name for the demo captain.
- Art pipeline: which image tool, and who produces the character sheets.

## Raised by prize briefs
- Hedera scope is bigger than the PRD: needs external revenue, a ledger, and an autonomous DeFi action. Which Hedera DeFi protocol, and do we chase one track or both $7k tracks?
- Hedera revenue source: who is the external counterparty paying the agent?
- ENS: parent name, network (mainnet vs Sepolia), and who registers it. Subnames need a name we control.
- Public repo is required for the Uniswap track. GitHub creation is still blocked from this session.

## Verified from official docs (2026-12-05)
- Uniswap v4 IS deployed on Base Sepolia (84532). Addresses in docs/vendor/UNISWAP_V4.md. Base Sepolia target confirmed.
- Hedera Agent Kit (Python) has account, HTS, HCS, EVM tools but no DEX tool. DeFi track needs a custom action.
- ENS agent records: ENSIP-25 agent-registration, ENSIP-26 agent-context and agent-endpoint.
- Still unverified: ETHGlobal prize briefs (authoritative), event dates and deadlines. My search did not find an event named "Agentic Markets".
