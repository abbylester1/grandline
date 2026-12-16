# Implementation Plan: Solana Parallel Deployment

**Branch**: `codex/solana` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/001-solana-parallel-deployment/spec.md`

**Note**: This template is filled in by the `$speckit-plan` command; its definition describes the execution workflow.

## Summary

Add Solana as a second GRANDLINE deployment while preserving Base. Reuse the existing battle engine, deterministic preset workflows, API, and game UI; add deployment-aware identity, configuration, execution, transaction watching, scoring, and explorer handling. Solana execution is routed through Jupiter behind GRANDLINE's validation and settlement boundary.

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: Python 3.11; TypeScript/Next.js; Rust/Anchor for the Solana program; existing Solidity/Foundry remains for Base

**Primary Dependencies**: FastAPI, Pydantic, LangGraph-compatible preset engine, Next.js, Privy React Auth, Jupiter Swap infrastructure, Solana SDK/Anchor, existing Foundry/viem Base stack

**Storage**: Existing store abstraction/Redis-compatible persistence, with deployment, wallet-chain, workflow-version, trade lifecycle, and result fields added compatibly

**Testing**: pytest for agents/API/integrations, TypeScript typecheck, Anchor/Rust program tests, Solana devnet integration tests, existing Foundry tests for Base

**Target Platform**: Vercel-hosted Next.js/API surfaces plus Solana testnet and existing Base Sepolia deployment

**Project Type**: Multi-service web application with chain-specific execution adapters and on-chain programs

**Performance Goals**: Preserve current arena polling and interaction responsiveness; show confirmed trade state without claiming success before confirmation; allow a first-time user to enter a battle in under 3 minutes

**Constraints**: Base behavior must not regress; chain identities must remain separate; Solana route/risk/settlement failures fail closed; route complexity stays hidden from players; initial Solana scope is testnet and constrained markets/workflows

**Scale/Scope**: One parallel Solana testnet deployment, the existing three preset workflows, one constrained market pair initially, two crews per battle, and additive API/UI changes

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The repository constitution is still the untouched template and defines no enforceable project-specific principles. Apply the feature specification's explicit gates: preserve Base, keep chain identities distinct, fail closed on uncertain execution, and validate independently on both chains. **Gate: PASS.**

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file ($speckit-plan command output)
├── research.md          # Phase 0 output ($speckit-plan command)
├── data-model.md        # Phase 1 output ($speckit-plan command)
├── quickstart.md        # Phase 1 output ($speckit-plan command)
├── contracts/           # Phase 1 output ($speckit-plan command)
└── tasks.md             # Phase 2 output ($speckit-tasks command - NOT created by $speckit-plan)
```

### Source Code (repository root)
<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
agents/grandline/
├── presets.py              # workflow catalog and deterministic behavior
├── graph.py                # chain-neutral crew workflow
├── battle.py               # chain-neutral lifecycle, reconciliation, scoring
├── onchain.py              # existing Base executor; keep intact
└── solana.py               # new Solana quote/execution adapter
apps/api/grandline_api/
├── auth.py                 # chain-aware Privy wallet identity
├── main.py                 # deployment/workflow-aware API
├── engine.py               # deployment-specific engine selection
├── txwatch.py              # preserve EVM watcher; add Solana confirmation path
└── events.py               # normalized chain-neutral event feed
apps/web/
├── lib/auth.tsx            # Privy Ethereum + Solana configuration
├── lib/api.ts              # additive chain-aware types
├── app/lobby/              # deployment and workflow selection
└── components/battle/      # human-readable chain-neutral states
contracts/                  # existing Base contracts and tests unchanged
programs/                   # new Solana Anchor workspace/programs
specs/001-solana-parallel-deployment/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/api.md
```

**Structure Decision**: Keep chain-neutral game behavior in the existing Python/API/UI layers, preserve the existing EVM contracts and executor, and add Solana-specific adapters plus an Anchor workspace. Chain-specific details enter through deployment configuration and execution interfaces rather than duplicated battle logic.

## Phase 0: Research Summary

Research decisions and alternatives are recorded in [research.md](research.md). The key decisions are parallel deployment, program-owned Solana state, Jupiter as hidden routing, deterministic preset workflows, chain-aware Privy identities, and reuse of the existing game surface.

## Phase 1: Design Summary

- [data-model.md](data-model.md) defines deployment, wallet, workflow, battle, trade, and result entities plus state transitions.
- [contracts/api.md](contracts/api.md) defines additive deployment discovery, workflow selection, battle creation, event, and transaction contracts.
- [quickstart.md](quickstart.md) defines regression, wallet, battle, failure-path, and Base-isolation validation.

## Constitution Check — Post-Design

**Status: PASS.** The design adds one Solana program and chain adapters because parallel deployment requires a chain-specific execution boundary. Existing Base code remains in place, deterministic workflows are reused, and independent tests prevent cross-chain regressions. No project constitution rule is violated because the repository constitution remains a placeholder template.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |
