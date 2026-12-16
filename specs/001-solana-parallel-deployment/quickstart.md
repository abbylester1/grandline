# Quickstart: Validate the Solana Parallel Deployment

This guide validates the feature without changing the existing Base deployment.

## Prerequisites

- Node.js 20+
- Python 3.11+
- Existing GRANDLINE virtual environment and dependencies
- Privy application configuration for the test environment
- Solana testnet RPC and explorer configuration
- Jupiter developer access/configuration for the selected test market
- Two test captains and test funds appropriate to the selected network

## 1. Run existing regression checks

From `/Users/abbylester/Grandline`:

```bash
bash scripts/qa/solana-gate.sh
./.venv/bin/pytest agents/tests apps/api/tests integrations/tests -q
cd apps/web && npx tsc --noEmit --incremental false
```

Expected result: the QA gate passes; without `SOLANA_RPC_URL`, live devnet smoke tests are explicitly skipped. Existing Base and mock test suites must pass before Solana-specific validation begins.

## 2. Verify Privy chain identity

1. Sign in with an Ethereum wallet and confirm the application records an Ethereum wallet identity.
2. Sign in or link a Solana wallet to a separate test account and confirm the application records a Solana wallet identity.
3. If both wallets are linked to one Privy user, confirm deployment selection chooses the matching wallet identity.
4. Confirm an Ethereum-only ENS action rejects a Solana wallet with a user-readable message.

Expected result: wallet addresses are never treated as chain-agnostic identities.

## 3. Create a Solana battle

1. Select the Solana test deployment.
2. Create a battle with the configured test market and equal starting capital.
3. Add two crews.
4. Select a different predefined workflow for each crew.
5. Start the battle.

Expected result: the battle records deployment, workflow keys, workflow versions, and equal starting conditions.

## 4. Run and observe a battle

1. Run enough rounds to produce both accepted and rejected workflow actions.
2. Watch the arena event feed.
3. Confirm that the UI shows game-language statuses and does not require route or account details.
4. Confirm each confirmed trade has a Solana transaction signature and explorer link.

Expected result: the arena remains understandable and every score-changing trade has chain evidence.

## 5. Exercise failure paths

Test each condition independently:

- No Jupiter route.
- Slippage or trade-size rejection.
- Expired or failed Solana transaction.
- Missing confirmation.
- Balance reconciliation mismatch.
- Attempted workflow change after battle start.

Expected result: the trade is shown as rejected, failed, or unresolved; it is not counted prematurely; and settlement fails closed when evidence is insufficient.

## 6. Confirm Base isolation

1. Run a Base battle while a Solana battle exists.
2. Confirm Base uses its existing transaction/explorer behavior.
3. Confirm Solana records do not appear as Base transactions and vice versa.
4. Re-run the existing regression suite.

Expected result: Base behavior is unchanged and both deployments can coexist.

See [data-model.md](data-model.md) for entity and state details and [contracts/](contracts/) for interface contracts.
