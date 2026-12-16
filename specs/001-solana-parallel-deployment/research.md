# Research: Solana Parallel Deployment

## Decision 1: Treat Solana as a parallel deployment, not a Base migration

**Decision**: Keep the existing Base/Uniswap deployment path intact and introduce chain-specific configuration and adapters for Solana.

**Rationale**: GRANDLINE already has a working Base battle lifecycle, preset workflows, API, UI, and tests. A parallel path reduces regression risk and allows independent chain validation.

**Alternatives considered**:

- Replace Base with Solana: rejected because it removes a working deployment and violates the product requirement.
- Fork the entire application for Solana: rejected because it would duplicate game logic and create divergent user experiences.

## Decision 2: Use Solana programs and PDAs for battle authority and escrow

**Decision**: The Solana deployment will use program-owned battle and crew state, with deterministic addresses for escrow and battle records.

**Rationale**: Solana programs own separate state accounts, and PDAs allow the program to control escrow without storing a private key. The program must remain the authority for battle rules, trade validation, scoring inputs, and settlement.

**Alternatives considered**:

- Backend-only custody: rejected because it would make the chain an observer rather than the enforcement boundary.
- User wallets signing every strategy action: rejected because it adds friction and does not fit automated battles.

Reference: [Solana PDAs](https://solana.com/developers/docs/core/pda), [Solana programs](https://solana.com/developers/docs/programs).

## Decision 3: Use Jupiter as the hidden Solana routing layer

**Decision**: Use Jupiter's current swap infrastructure for route discovery and swap construction, while GRANDLINE validates the permitted market, assets, amounts, slippage, and execution state.

**Rationale**: Jupiter provides access to Solana liquidity without exposing venue selection to players. The existing product promise is a game, so route construction belongs behind the execution boundary.

**Alternatives considered**:

- Directly integrate one AMM: simpler to constrain, but less flexible and less representative of Solana liquidity.
- Allow arbitrary Jupiter routes: rejected because route accounts, programs, assets, and slippage must be constrained by battle rules.

Reference: [Jupiter Developer Platform](https://developers.jup.ag/), [Jupiter custom swap logic](https://developers.jup.ag/docs/guides/how-to-build-a-custom-swap-with-metis).

## Decision 4: Keep predefined workflows deterministic

**Decision**: Reuse the existing preset workflow model as the first Solana workflow catalog. The selected workflow is recorded before a battle starts and cannot change during a battle.

**Rationale**: Presets already exist, are explainable to players, and preserve the high-engagement game loop without requiring LLM calls.

**Alternatives considered**:

- Require LLM agents for Solana: rejected for MVP because it adds operational and trust complexity without improving the core game loop.
- Allow arbitrary user code: rejected for security, fairness, and onboarding reasons.

## Decision 5: Make chain identity explicit in authentication and records

**Decision**: Store wallet address together with chain type. Privy remains the shared application identity provider, while Base and Solana wallet identities remain distinct.

**Rationale**: A user can have multiple linked wallets. Chain-specific identity is required to select the correct wallet, avoid address collisions, and prevent Ethereum-only features such as ENS from being applied to Solana wallets.

Reference: [Privy access tokens](https://docs.privy.io/authentication/user-authentication/access-tokens).

## Decision 6: Reuse the existing game surface and translate technical states

**Decision**: Preserve the current landing, lobby, arena, event feed, transaction history, and result pages. Add deployment-aware labels and Solana explorer links, but expose game states rather than routing internals.

**Rationale**: Engagement and comprehension are the primary product constraints. Players should see proposed, approved, executed, rejected, or unresolved—not route accounts and transaction-construction details.

## Open validation items

- Confirm the chosen Solana testnet market and token pair before deployment configuration is finalized.
- Confirm whether Jupiter execution is composed through a GRANDLINE Solana program or submitted by a constrained backend executor for the first milestone; the former is the target trust model, while the latter may be used only for an isolated prototype.
- Confirm the Privy dashboard configuration for embedded and external Solana wallets in the target application.
