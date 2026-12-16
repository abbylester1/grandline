# Tasks: Solana Parallel Deployment

**Input**: Design documents from `/specs/001-solana-parallel-deployment/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md, quickstart.md

**Organization**: Tasks are grouped by user story. Base remains supported throughout.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the Solana deployment boundary without altering the existing Base path.

- [X] T001 Add deployment feature configuration and environment placeholders in `.env.example`
- [ ] T002 [P] Add Solana development dependencies and workspace metadata in `programs/Anchor.toml` and `programs/Cargo.toml`
- [ ] T003 [P] Add deployment, workflow, wallet-chain, and transaction state types in `apps/api/grandline_api/types.py`
- [X] T004 [P] Add chain-aware frontend constants and display metadata in `apps/web/lib/api.ts`
- [ ] T005 Add Solana deployment documentation and local prerequisites in `docs/SOLANA.md`

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Build shared chain-aware primitives before implementing individual user journeys.

- [ ] T006 Extend the persistence schema/serialization for deployment identity and workflow version fields in `apps/api/grandline_api/store.py`
- [X] T007 Update Privy identity parsing to accept Ethereum and Solana wallets with chain metadata in `apps/api/grandline_api/auth.py`
- [X] T008 Add chain-specific wallet ownership keys and migration-safe lookup behavior in `apps/api/grandline_api/auth.py`
- [X] T009 Restrict Ethereum-only ENS linking to Ethereum wallet identities in `apps/api/grandline_api/main.py`
- [X] T010 Add deployment discovery and workflow discovery contracts in `apps/api/grandline_api/main.py`
- [ ] T011 Normalize chain-neutral transaction states and explorer URL generation in `apps/api/grandline_api/txwatch.py`
- [ ] T012 [P] Add unit coverage for chain-aware Privy identities and wallet collision handling in `apps/api/tests/test_auth.py`
- [X] T013 [P] Add API contract coverage for deployment and workflow discovery in `apps/api/tests/test_deployments.py`
- [ ] T014 [P] Add Solana transaction lifecycle fixtures and state classification tests in `apps/api/tests/test_solana_txwatch.py`
- [ ] T015 Add a chain-neutral execution interface for Base and Solana adapters in `agents/grandline/interfaces.py`

**Checkpoint**: Chain identity, deployment selection, workflow metadata, and transaction lifecycle are available without changing Base behavior.

## Phase 3: User Story 1 - Choose a workflow and enter a Solana battle (Priority: P1) 🎯 MVP

**Goal**: A user can authenticate, choose Solana, select a predefined workflow, and enter a Solana battle.

**Independent Test**: A test user selects Solana, signs in with a Solana wallet or email path, selects a workflow, joins a battle, and sees the selected workflow and deployment in the arena.

- [X] T016 [P] [US1] Configure Privy embedded Ethereum and Solana wallet options without removing email login in `apps/web/lib/auth.tsx`
- [X] T017 [P] [US1] Add deployment selector and deployment-aware login continuation in `apps/web/app/lobby/page.tsx`
- [ ] T018 [P] [US1] Add workflow cards with descriptions and selection state in `apps/web/components/WorkflowPicker.tsx`
- [ ] T019 [US1] Add workflow selection to crew creation and battle join requests in `apps/web/app/crew/new/page.tsx` and `apps/web/app/lobby/page.tsx`
- [X] T020 [US1] Validate deployment and workflow availability during battle creation and crew registration in `apps/api/grandline_api/main.py`
- [X] T021 [US1] Persist immutable deployment key on battle creation in `apps/api/grandline_api/main.py`
- [ ] T022 [P] [US1] Add API tests for Solana battle creation, workflow selection, and post-start workflow immutability in `apps/api/tests/test_solana_battles.py`
- [ ] T023 [US1] Add frontend integration coverage for deployment and workflow selection in `apps/web/tests/lobby-workflow.spec.ts`

**Checkpoint**: Users can enter a Solana battle with a selected workflow, while Base creation and joining still work.

## Phase 4: User Story 2 - Watch a fair, understandable strategy battle (Priority: P1)

**Goal**: Solana battles run with equal conditions and readable event, risk, score, and settlement states.

**Independent Test**: Run a two-crew Solana test battle, produce accepted and rejected actions, and verify the arena and final result.

- [ ] T024 [P] [US2] Add the Solana Anchor battle state, crew state, and escrow account definitions in `programs/grandline/src/state.rs`
- [ ] T025 [P] [US2] Add battle lifecycle instructions and equal-capital validation in `programs/grandline/src/instructions/battle.rs`
- [ ] T026 [P] [US2] Add trade validation, risk-limit enforcement, and allowed-market checks in `programs/grandline/src/instructions/trade.rs`
- [ ] T027 [P] [US2] Add settlement, finalization, and bounty transfer instructions in `programs/grandline/src/instructions/settlement.rs`
- [ ] T028 [US2] Emit structured Solana events for battle, trade, rejection, reconciliation, and settlement states in `programs/grandline/src/events.rs`
- [ ] T029 [US2] Add Anchor unit and program tests for lifecycle, escrow, rejected trades, unauthorized calls, and settlement in `programs/grandline/tests/grandline.ts`
- [ ] T030 [US2] Implement Solana market data and quote adapter for the constrained test market in `agents/grandline/solana.py`
- [ ] T031 [US2] Implement constrained Jupiter route construction and execution behind the executor interface in `agents/grandline/solana.py`
- [ ] T032 [US2] Add Solana signature submission, confirmation, expiry, and failure handling in `apps/api/grandline_api/solana_txwatch.py`
- [ ] T033 [US2] Register the Solana execution adapter and preserve the existing Base adapter in `apps/api/grandline_api/engine.py`
- [ ] T034 [US2] Normalize Solana program events into the existing battle event feed in `apps/api/grandline_api/events.py`
- [ ] T035 [US2] Add deployment-aware transaction records and Solana explorer links in `apps/api/grandline_api/main.py`
- [ ] T036 [US2] Render human-readable Solana trade, risk, unresolved, and settlement states in `apps/web/components/battle/ActionDetail.tsx` and `apps/web/components/battle/Timeline.tsx`
- [ ] T037 [US2] Add deployment and workflow labels to the arena and result views in `apps/web/app/arena/[id]/page.tsx` and `apps/web/app/bounty/[id]/page.tsx`
- [ ] T038 [P] [US2] Add end-to-end Solana battle lifecycle tests in `apps/api/tests/test_solana_battle_flow.py`
- [ ] T039 [P] [US2] Add failure-path tests for missing routes, expired signatures, failed confirmations, and balance mismatch in `apps/api/tests/test_solana_failures.py`

**Checkpoint**: A Solana battle can run, show readable progress, and settle only from confirmed and reconciled evidence.

## Phase 5: User Story 3 - Preserve Base while adding Solana (Priority: P1)

**Goal**: Base and Solana deployments coexist without cross-chain data or behavior regressions.

**Independent Test**: Run Base and Solana battles concurrently and verify chain-specific identity, records, execution states, and explorer links remain separate.

- [ ] T040 [P] [US3] Add regression coverage for existing Base battle creation, execution, settlement, and explorer output in `apps/api/tests/test_base_regression.py`
- [ ] T041 [P] [US3] Add cross-deployment identity and wallet isolation tests in `apps/api/tests/test_cross_deployment_identity.py`
- [ ] T042 [US3] Make battle, crew, transaction, and result serialization deployment-aware without changing existing Base field meanings in `apps/api/grandline_api/main.py`
- [ ] T043 [US3] Preserve Base-specific EVM transaction watching and explorer links alongside Solana states in `apps/api/grandline_api/txwatch.py`
- [ ] T044 [US3] Add Base/Solana deployment labels and explorer routing to shared frontend transaction components in `apps/web/components/battle/TxHistory.tsx` and `apps/web/lib/api.ts`
- [ ] T045 [US3] Add simultaneous Base and Solana battle validation to `specs/001-solana-parallel-deployment/quickstart.md` and `apps/web/tests/cross-deployment.spec.ts`

**Checkpoint**: Existing Base flows pass unchanged while Solana flows operate independently.

## Phase 6: User Story 4 - Hide execution complexity (Priority: P2)

**Goal**: Players experience a game-first interface and do not need to understand Jupiter or Solana internals.

**Independent Test**: A first-time user completes the battle flow without reading technical documentation or entering route/account/fee details.

- [ ] T046 [P] [US4] Add player-facing copy for proposed, approved, executed, rejected, failed, and unresolved states in `apps/web/lib/messages.ts`
- [ ] T047 [P] [US4] Hide route construction, venue selection, account setup, and fee details from default arena surfaces in `apps/web/components/battle/DetailsDrawer.tsx` and `apps/web/components/battle/ActionDetail.tsx`
- [ ] T048 [US4] Add clear recovery actions for wallet, route, confirmation, and settlement failures in `apps/web/components/States.tsx` and `apps/web/lib/messages.ts`
- [ ] T049 [US4] Add first-time flow test covering sign-in, deployment selection, workflow choice, battle entry, and result comprehension in `apps/web/tests/first-time-solana-flow.spec.ts`

**Checkpoint**: A player can complete and understand the main Solana battle loop without technical knowledge.

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Security, observability, documentation, and release validation.

- [ ] T050 [P] Add structured Solana execution and settlement logs with redaction in `apps/api/grandline_api/solana_txwatch.py`
- [ ] T051 [P] Add security tests for unauthorized program calls, invalid route accounts, invalid mints, replayed trades, and double settlement in `programs/grandline/tests/security.ts`
- [ ] T052 [P] Add deployment-specific configuration documentation and safe testnet key guidance in `docs/SOLANA.md`
- [ ] T053 Run the full Python, TypeScript, Foundry, and Anchor test suites from `specs/001-solana-parallel-deployment/quickstart.md`
- [ ] T054 Run the complete manual quickstart validation and record results in `specs/001-solana-parallel-deployment/validation.md`
- [ ] T055 Review Base/Solana UI copy, remove accidental protocol jargon, and update `apps/web/app/about/page.tsx` and `apps/web/app/page.tsx`

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1**: No dependencies; establishes configuration and workspace structure.
- **Phase 2**: Depends on Phase 1; blocks all user-story work.
- **Phase 3 / US1**: Depends on Phase 2; MVP entry flow.
- **Phase 4 / US2**: Depends on Phase 2 and the battle entry contracts from US1; delivers the playable Solana battle.
- **Phase 5 / US3**: Depends on Phase 2 and can run alongside US2; validates Base preservation and separation.
- **Phase 6 / US4**: Depends on US1 and US2 UI states; improves the player experience.
- **Phase 7**: Depends on all desired MVP phases.

### User Story Dependencies

- **US1**: Foundational only; first MVP slice.
- **US2**: Depends on the deployment/workflow identity established by US1, but its program and adapter work can begin in parallel after Phase 2.
- **US3**: Foundational only; regression work can run in parallel with US2.
- **US4**: Depends on the user-visible states produced by US1 and US2.

### Parallel Opportunities

- Phase 1 tasks T002–T004 can run in parallel.
- Phase 2 tasks T012–T014 can run in parallel after shared types are defined.
- US2 program files T024–T027 can be developed in parallel before integration T028.
- US2 frontend tasks T036–T037 can run in parallel with Solana backend tasks T030–T035.
- US3 regression tasks T040–T041 can run in parallel with US2 implementation.
- US4 copy and UI tasks T046–T048 can run in parallel after the event states are agreed.

## Implementation Strategy

### MVP First

1. Complete Setup and Foundational phases.
2. Complete US1 so a user can select Solana and a workflow.
3. Complete the smallest US2 slice: one constrained market, one Jupiter route path, two crews, confirmed trade state, and final result.
4. Complete US3 Base regression validation.
5. Stop and validate the playable Solana battle before expanding workflows or markets.

### Incremental Delivery

1. Chain-aware identity and deployment discovery.
2. Workflow selection and battle configuration.
3. Solana battle program and constrained execution.
4. Arena/event/result presentation.
5. Base isolation and regression coverage.
6. Game-first copy and recovery UX.
7. Security hardening and testnet validation.

## Independent Test Criteria

- **US1**: A user can authenticate, select Solana, choose a workflow, join a battle, and see the selection recorded.
- **US2**: Two crews can run a Solana battle with visible accepted/rejected actions and a reproducible settled result.
- **US3**: Base and Solana battles can coexist without wallet, transaction, result, or explorer cross-contamination.
- **US4**: A first-time user can complete the main flow without understanding Jupiter routing or Solana transaction mechanics.
