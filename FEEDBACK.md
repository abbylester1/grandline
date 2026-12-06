# Uniswap v4 developer feedback

Built for ETHGlobal Agentic Markets 2026. GRANDLINE uses a custom v4 hook (`GrandlineBattleHook`, `beforeSwap` + `afterSwap`) on a Base Sepolia USDC/WETH pool. Two per-crew executor contracts swap through it; the hook only lets registered executors trade, within per-direction caps, exact-input only.

Everything below came from the actual build (see `contracts/README.md`, `docs/vendor/UNISWAP_V4.md` and git history). The one item marked **[DRAFT]** needs the author's reason before submitting.

## What worked
- Hook permissions as address bits, with `Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG` and `HookMiner.find`: clear once understood, and `getHookPermissions()` failing loudly on a mismatch caught mistakes early.
- Base Sepolia deployments (PoolManager, StateView, Quoter, PositionManager) are all published in one docs table.
- `StateView.getSlot0` / `getLiquidity` made reading pool price and depth from Python a plain `eth_call`, with no indexer.
- `deployCodeTo` in tests: placing the hook at any flagged address kept hook tests fast.
- Simulating a swap before signing meant hook rule violations failed with no gas spent.

## What was hard or unclear
- **Hook deploy from a keystore sender with forge 1.8.** `new Hook{salt: salt}(...)` inside a script ran from the EOA instead of the CREATE2 deployer, so the hook landed at an address without the mined flag bits. The Base Sepolia simulation reverted with `HookAddressNotValid`. Fix: call the CREATE2 factory (`0x4e59b448...956C`) directly with `salt ++ creationCode ++ args`. A docs note on this forge behaviour would have saved hours.
- **Dependency drift.** Latest `v4-periphery` moved `BaseHook`, so I pinned `v4-core` and `v4-periphery` to the commits the v4-template uses (via OpenZeppelin uniswap-hooks). The docs and template did not agree on which commits work together.
- **Pool decimals and price.** USDC is 6 decimals, WETH 18. Converting `sqrtPriceX96` to a human price needed manual `10 ** (d0 - d1)` scaling and token-order handling. A helper or worked example would help.
- **Hook `sender` identity.** In `beforeSwap`, `sender` is whoever called `PoolManager.swap`. Because the executor contract calls it from inside `unlockCallback`, `sender` is the executor, which is what the hook checks against its registry (`GrandlineBattleHook.sol:74-76`). The crew and battle ride in `hookData` (`abi.encode(battleId, crewId)`). Working out that `sender` is the swap caller and not the end user, and how routers change that, took reading the core code.
- **Quotes.** Quotes come from simulating the real swap path on the pool (so hook rules and minimum output fail before any gas is spent), cross-checked against spot price from `StateView.getSlot0`. We did not use the V4Quoter. **[DRAFT]** add your reason for skipping it, or delete this bullet.
- **Thin test pool.** With shallow testnet liquidity, a crew's own buys moved the price it was valued at. Not a Uniswap bug, but testnet pools with usable depth are hard to source.

## Suggestions
- Document the forge CREATE2 sender behaviour next to the HookMiner section in the hook-deployment guide.
- Publish a tested "compatible commit set" for `v4-core`, `v4-periphery`, `forge-std` and hook libraries.
- Add a short `sqrtPriceX96` → price example with mixed decimals to the docs.
- Add a sample hook that restricts swaps to an allow-listed caller (the "who may trade" pattern), including the `sender` semantics.
- Keep a funded, documented testnet pool per chain for hackathons.

## Submission
- [ ] Resolve the **[DRAFT]** bullet and add anything missed.
- [ ] Submit the Uniswap Developer Feedback Form (https://developers.uniswap.org/hackathon-feedback) with the repo URL and a link to this file.
