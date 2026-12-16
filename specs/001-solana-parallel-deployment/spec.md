# Feature Specification: Solana Parallel Deployment

**Feature Branch**: `codex/solana`
**Created**: 2026-12-15
**Status**: Draft
**Input**: Create a parallel Solana deployment for GRANDLINE while preserving the existing Base deployment. Add Solana wallet support through Privy, allow users to choose predefined workflows, and integrate Jupiter Router without reducing the existing game experience.

## User Scenarios & Testing

### User Story 1 - Choose a workflow and enter a Solana battle (Priority: P1)

A player can sign in, choose a Solana wallet or email-based account, select a predefined trading workflow for their crew, and enter a Solana battle without needing to understand routing, transactions, or chain-specific setup.

**Why this priority**: The core value is a playable strategy battle. Solana support is only useful if a player can reach a battle quickly and understand what to do.

**Independent Test**: Sign in with a test account, create or select a crew, choose a workflow, join a Solana battle, and confirm that the arena displays the selected workflow and battle status.

**Acceptance Scenarios**:

1. **Given** a visitor is not signed in, **When** they choose to join a Solana battle, **Then** they can sign in with an available wallet or email method and return to the intended battle flow.
2. **Given** a signed-in player has a crew, **When** they create or join a Solana battle, **Then** they can choose one available predefined workflow before entering the battle.
3. **Given** a player has selected a workflow, **When** the battle begins, **Then** the arena shows the selected workflow in the crew's identity and status.

### User Story 2 - Watch a fair, understandable strategy battle (Priority: P1)

A player or spectator can watch two crews compete in a Solana battle with the same market, starting conditions, visible progress, trade events, risk outcomes, and score presentation as the existing GRANDLINE experience.

**Why this priority**: Engagement and comprehension matter more than exposing blockchain complexity. The parallel deployment must feel like the same game, not a separate technical product.

**Independent Test**: Run a completed Solana test battle and verify that the arena communicates crew identities, workflow choices, round progress, accepted/rejected actions, score changes, and the final result.

**Acceptance Scenarios**:

1. **Given** two crews have joined with equal starting conditions, **When** the battle runs, **Then** both crews receive the same market opportunity and battle rules.
2. **Given** a workflow proposes an action, **When** the action is accepted or rejected, **Then** the arena shows a human-readable event explaining the outcome without requiring the player to inspect a transaction.
3. **Given** a battle reaches its end, **When** the result is available, **Then** the winner, final scores, workflow names, and settlement status are visible in the existing result experience.

### User Story 3 - Preserve Base while adding Solana (Priority: P1)

An existing GRANDLINE user can continue using the Base deployment with its current login, battles, workflows, results, and transaction links while Solana is introduced as an additional deployment option.

**Why this priority**: Solana is additive. Existing users and the Base demo must not regress while the new chain is developed and tested.

**Independent Test**: Run the existing Base test and demo flows, then run the Solana flow separately; confirm that chain-specific configuration, wallet identity, battle data, execution status, and explorer links do not cross-contaminate.

**Acceptance Scenarios**:

1. **Given** a user selects Base, **When** they sign in and enter a battle, **Then** the existing Base behavior remains available and unchanged from the user's perspective.
2. **Given** a user selects Solana, **When** they enter a battle, **Then** Solana-specific wallet, execution, and explorer information is used without altering the Base battle.
3. **Given** both deployments exist, **When** a user views a captain or crew profile, **Then** chain identity and battle history remain distinguishable.

### User Story 4 - Hide execution complexity (Priority: P2)

A player sees strategy, risk, trade outcome, and score language rather than needing to understand route construction, account setup, fees, or liquidity venue selection.

**Why this priority**: Reducing cognitive load is necessary for high engagement and a strong first-time experience.

**Independent Test**: Conduct a first-time battle walkthrough with a user unfamiliar with Solana and confirm they can complete the primary flow without external documentation.

**Acceptance Scenarios**:

1. **Given** a trade is being prepared, **When** the player views the arena, **Then** the interface communicates progress using game terms such as proposed, approved, executed, or rejected.
2. **Given** a chain or routing failure occurs, **When** the player views the battle, **Then** they receive a clear next step and the system does not claim that a trade completed when it did not.
3. **Given** the user has no wallet yet, **When** they choose an email-based sign-in path, **Then** the system provides an appropriate wallet/account path or clearly explains the next required action.

## Edge Cases

- A user has both an Ethereum wallet and a Solana wallet linked to the same account; the selected deployment must use the correct chain identity.
- A user signs in by email and has no wallet available for the selected deployment.
- A Solana transaction is delayed, expires, fails, or cannot be confirmed; the arena must show an unresolved or failed state rather than a successful trade.
- Jupiter cannot find a route or returns a route that violates the battle's allowed market or risk rules.
- A workflow is removed or disabled after a crew selected it; existing battles retain their recorded workflow and new battles cannot select the unavailable option.
- A Base battle and Solana battle are active at the same time for the same user.
- A player reconnects after a battle has ended or while a result is being settled.
- A user attempts to change a crew's workflow after the battle has started.

## Requirements

### Functional Requirements

- **FR-001**: The system MUST offer Solana as an additional deployment option without removing or changing the existing Base deployment.
- **FR-002**: The system MUST identify the selected deployment before a user creates, joins, watches, or settles a battle.
- **FR-003**: The system MUST support Privy sign-in with a Solana wallet while continuing to support the existing authentication methods.
- **FR-004**: The system MUST associate a linked wallet with its chain type and MUST NOT treat Ethereum and Solana wallet identities as interchangeable.
- **FR-005**: The system MUST allow a crew captain to choose one predefined workflow from the workflows available for the selected deployment.
- **FR-006**: The system MUST record the selected workflow as part of the crew's battle configuration before the battle starts.
- **FR-007**: The system MUST prevent workflow changes after a battle has started.
- **FR-008**: The system MUST execute Solana battles through an approved routing and settlement path while keeping route construction and venue selection hidden from players.
- **FR-009**: The system MUST enforce equal starting conditions, shared market context, trade limits, slippage limits, and drawdown limits for both crews.
- **FR-010**: The system MUST treat deterministic workflow and risk rules as authoritative over user-facing labels, proposals, or off-chain calculations.
- **FR-011**: The system MUST show every Solana trade as proposed, approved, rejected, submitted, confirmed, failed, or unresolved.
- **FR-012**: The system MUST not count a Solana trade in the score until the chain confirms it according to the deployment settlement policy.
- **FR-013**: The system MUST calculate and display battle scores using one shared valuation policy for both crews.
- **FR-014**: The system MUST provide Solana explorer links for confirmed Solana transactions and retain existing Base explorer links for Base transactions.
- **FR-015**: The system MUST keep chain-specific battle, wallet, transaction, and result data distinguishable in API responses and user-facing views.
- **FR-016**: The system MUST provide human-readable progress and failure messages that do not require users to understand Solana routing, accounts, fees, or transaction mechanics.
- **FR-017**: The system MUST preserve the existing landing, lobby, arena, trade timeline, and result experiences for Base users.
- **FR-018**: The system MUST support independent testing of Base and Solana battle flows without requiring one chain to be available for the other chain's tests.
- **FR-019**: The system MUST fail closed when route validation, risk validation, settlement confirmation, or balance reconciliation cannot establish a trustworthy result.
- **FR-020**: The system MUST retain enough battle and workflow history for a user to understand why a trade was accepted, rejected, or failed after reconnecting.

### Key Entities

- **Deployment**: A supported chain environment, including chain identity, wallet type, market configuration, explorer, and execution status policy.
- **Workflow**: A named, user-selectable trading behavior with a description, constraints, and deterministic decision rules.
- **Crew Battle Configuration**: The selected deployment, workflow, starting conditions, and limits assigned to one crew in one battle.
- **Trade Attempt**: A proposed action and its lifecycle from validation through chain confirmation or failure.
- **Battle Result**: The shared valuation, scores, winner, settlement state, and evidence for both crews.
- **Chain Wallet Identity**: A user's wallet address together with its chain type.

## Success Criteria

### Measurable Outcomes

- **SC-001**: A first-time user can select a deployment, sign in, choose a workflow, and enter a battle in under 3 minutes without external documentation.
- **SC-002**: At least 90% of test users can identify which crew won and which workflow each crew used after watching a completed battle.
- **SC-003**: At least 95% of confirmed trades shown in the arena have a matching confirmed chain receipt and explorer link.
- **SC-004**: No Base regression test fails because Solana configuration, wallet identity, routing, or settlement logic was introduced.
- **SC-005**: Solana and Base battle records remain correctly separated in 100% of cross-deployment integration tests.
- **SC-006**: When a Solana trade is delayed or fails, 100% of test cases display a non-success state and do not include the trade in the final score prematurely.
- **SC-007**: A player can complete the primary battle flow without seeing or entering route addresses, account addresses, fee settings, or transaction-construction details.
- **SC-008**: Every completed Solana battle has a reproducible result containing both crews' workflow selections, confirmed trades, valuation inputs, and settlement status.

## Assumptions

- The existing Base deployment remains the compatibility baseline and is not migrated or removed.
- Solana is introduced first as a testnet deployment; real-value production behavior is out of scope.
- The initial Solana battle supports a constrained market and limited predefined workflows rather than arbitrary user-authored strategies.
- Jupiter Router is the initial Solana routing integration, while GRANDLINE retains responsibility for battle rules, risk checks, scoring, and settlement state.
- Privy remains the shared authentication provider; chain-specific wallet identities are stored separately from the application identity.
- Existing preset workflows are the starting workflow catalog and may be expanded after the parallel deployment is stable.
- ENS behavior remains specific to Ethereum identities unless a separate Solana naming feature is designed.
- Users may watch a battle without signing a transaction; actions requiring ownership or funding require the appropriate wallet/account.
