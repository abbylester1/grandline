# Data Model: Solana Parallel Deployment

## Deployment

Represents one supported chain environment.

| Field | Type | Rules |
|---|---|---|
| `key` | string | Stable identifier such as `base-sepolia` or `solana-devnet` |
| `chain_type` | enum | `ethereum` or `solana` |
| `chain_id` | string/integer | Required by the target network |
| `display_name` | string | User-facing name |
| `explorer_tx_base_url` | string | Required for confirmed transaction links |
| `enabled` | boolean | Disabled deployments cannot create or join new battles |
| `market_config` | object | Allowed pair, token metadata, and market identifier |

## ChainWalletIdentity

Represents a wallet linked to an application user.

| Field | Type | Rules |
|---|---|---|
| `user_id` | identifier | Required |
| `chain_type` | enum | Wallet chain type; part of uniqueness key |
| `address` | string | Normalized for its chain; never assumed cross-chain |
| `verified_at` | timestamp | Set only after valid Privy identity verification |

One user may have one or more chain wallet identities. ENS linking is valid only for Ethereum identities.

## Workflow

Represents a selectable deterministic strategy.

| Field | Type | Rules |
|---|---|---|
| `key` | string | Stable unique workflow key |
| `label` | string | Short player-facing name |
| `description` | string | Explains behavior and tradeoff |
| `enabled_deployments` | list | Controls where the workflow may be selected |
| `version` | string | Recorded with battle selection |

## Battle

Represents a competition between two crews on one deployment.

| Field | Type | Rules |
|---|---|---|
| `deployment_key` | string | Immutable after creation |
| `status` | enum | `CREATED`, `CREWS_REGISTERED`, `ACTIVE`, `SETTLING`, `COMPLETED` |
| `pool_or_market_id` | string | Must match deployment allowlist |
| `starting_capital` | integer/string | Equal for both crews |
| `risk_configuration` | object | Trade, slippage, drawdown, and timing limits |
| `start_time` / `end_time` | timestamp | Immutable battle window |
| `settlement_policy` | object | Confirmation depth, valuation, and failure behavior |

## CrewBattleConfiguration

Associates one crew with one battle.

| Field | Type | Rules |
|---|---|---|
| `battle_id` | identifier | Required |
| `crew_id` | identifier | Exactly two per battle |
| `workflow_key` | string | Must be enabled for the deployment |
| `workflow_version` | string | Immutable once the battle starts |
| `seat` | enum | `A` or `B` |

## TradeAttempt

Tracks the lifecycle of one proposed or executed action.

| Field | Type | Rules |
|---|---|---|
| `battle_id` / `crew_id` | identifiers | Required |
| `round` | integer | Monotonic within a crew |
| `proposal` | object | Action, assets, amount, minimum output, slippage |
| `risk_decision` | enum | `APPROVED` or `REJECTED` |
| `execution_state` | enum | `PROPOSED`, `SUBMITTED`, `CONFIRMED`, `FAILED`, `UNRESOLVED` |
| `transaction_signature` | string | Required once submitted on Solana |
| `confirmed_at` | timestamp | Required for score inclusion |
| `failure_reason` | string | Required for failed/unresolved states |

## BattleResult

Represents the final reproducible result.

| Field | Type | Rules |
|---|---|---|
| `battle_id` | identifier | Required |
| `valuation_inputs` | object | Shared prices and valuation timestamp |
| `crew_results` | object | Final balances, return, drawdown, trade counts |
| `winner_crew_id` | identifier/null | Null for exact tie or no valid winner |
| `settlement_state` | enum | `PENDING`, `SETTLED`, `BLOCKED` |
| `result_hash` | string | Reproducibility/integrity record |

## State transitions

```text
Battle CREATED
  → CREWS_REGISTERED (two valid crew configurations)
  → ACTIVE (creator starts within valid window)
  → SETTLING (battle window ends)
  → COMPLETED (final reconciliation and settlement succeed)
```

Any unresolved or untrusted trade prevents it from contributing to score and may move settlement to `BLOCKED` until reconciliation completes.
