# BattleManager v2: settler role and on-chain result

**Status: written and tested (23 forge tests), NOT deployed.** The Base Sepolia contracts in the README are still v1.

## What changes
- `constructor(admin, settler)`. The **admin** creates, registers and starts battles. The **settler** may only call
  `endBattle` and `completeBattle`. It cannot create or start battles, change rules or move funds. The admin can also
  close battles (so a lost settler key never strands one) and can rotate the settler with `setSettler`.
- `completeBattle(battleId, winner, resultHash)` commits the result on-chain: `winner` is `crewA`, `crewB` or
  `bytes32(0)` for an exact tie, and `resultHash` must be non-zero. Stored in `resultOf(battleId)` and emitted in
  `BattleCompleted(battleId, winner, resultHash)`.
- On-chain `crewId` is `keccak256(<API crew id>)`.

## Checking a result without trusting the API
1. `GET /battles/{id}/leaderboard` returns `result` and `result_hash`.
2. Recompute `keccak256(json.dumps(result, sort_keys=True, separators=(",", ":")))`; it must equal `result_hash`.
3. `BattleManager.resultOf(onchainBattleId)` must return the same `resultHash` and the winner's `keccak256(crew id)`.

## Why a redeploy
The hook stores the manager as `immutable` and the pool key contains the hook address, so a new manager means a new
hook and a new pool. Existing battles stay on v1. Steps: deploy with `SETTLER=<settler address> forge script
DeployGrandline`, create and fund a new pool, point `GRANDLINE_*` at the new addresses, set `GRANDLINE_MANAGER_ADDRESS`
and put the **settler** key (not the admin key) in `GRANDLINE_CHAIN_ADMIN_KEY`.
