# Uniswap v4 developer feedback

Built for ETHGlobal Agentic Markets 2026. GRANDLINE uses a custom v4 hook (`GrandlineBattleHook`, `beforeSwap` + `afterSwap`) on a Base Sepolia USDC/WETH pool. Two per-crew executor contracts swap through it; the hook only lets registered executors trade, within per-direction caps, exact-input only.

Everything below came from the actual build (see `contracts/README.md`, `docs/vendor/UNISWAP_V4.md` and git history). Items marked **[DRAFT]** are my reading and need the author's confirmation before submitting.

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
- **Hook sender identity.** In `beforeSwap`, `sender` is the router or caller, not the end user. I used a dedicated executor contract per crew and checked `sender` against a registry. How `sender` and `hookData` relate to routers was something I had to work out from the code. **[DRAFT]** confirm this matches what you found.
- **Quotes.** Quotes come from simulating the swap on the pool, then checking against spot, rather than the V4Quoter. **[DRAFT]** say why (cost? integration effort? hook compatibility?) before submitting.
- **Thin test pool.** With shallow testnet liquidity, a crew's own buys moved the price it was valued at. Not a Uniswap bug, but testnet pools with usable depth are hard to source.

## Suggestions
- Document the forge CREATE2 sender behaviour next to the HookMiner section in the hook-deployment guide.
- Publish a tested "compatible commit set" for `v4-core`, `v4-periphery`, `forge-std` and hook libraries.
- Add a short `sqrtPriceX96` → price example with mixed decimals to the docs.
- Add a sample hook that restricts swaps to an allow-listed caller (the "who may trade" pattern), including the `sender` semantics.
- Keep a funded, documented testnet pool per chain for hackathons.

## Submission
- [ ] Review the **[DRAFT]** items and add anything I missed.
- [ ] Submit the official Uniswap Developer Feedback Form with the repo URL and a link to this file.
