# Uniswap v4 reference (fetched from official docs)

Sources: https://developers.uniswap.org/docs/protocols/v4/deployments and .../guides/hooks/hook-deployment (fetched 2026-12-05). Re-verify addresses on BaseScan before deploying.

## Base Sepolia (chain id 84532): v4 is deployed
| Contract | Address |
|---|---|
| PoolManager | 0x05E73354cFDd6745C338b50BcFDfA3Aa6fA03408 |
| Universal Router | 0x492e6456d9528771018deb9e87ef7750ef184104 |
| Universal Router 2.1.2 | 0x8702463e73f74d0b6765aBceb314Ef07aCb92650 |
| PositionManager | 0x4b2c77d209d3405f41a037ec6c77f7f5b8e2ca80 |
| StateView | 0x571291b572ed32ce6751a2cb2486ebee8defb9b4 |
| Quoter (V4Quoter) | 0x5e6B8B8AFA7e5CEF6C09dd2A67aBA9FB12C75623 |
| PoolSwapTest | 0x8b5bcc363dde2614281ad875bad385e0a785d3b9 |
| PoolModifyLiquidityTest | 0x37429cd17cb1454c34e7f50b09725202fd533039 |
| Permit2 | 0x000000000022D473030F116dDEE9F6B43aC78BA3 |

Also deployed on: Unichain Sepolia (1301), Sepolia (11155111), Arbitrum Sepolia (421614). Base Sepolia stays the target.

## Hook address mining
- Permissions are encoded in the low bits of the hook address. BEFORE_SWAP_FLAG = 1 << 7, AFTER_SWAP_FLAG is the 7th bit (1 << 6). Use `Hooks.BEFORE_SWAP_FLAG | Hooks.AFTER_SWAP_FLAG` from v4-core, never hand-written bits.
- `HookMiner.find(CREATE2_DEPLOYER, flags, type(Hook).creationCode, abi.encode(poolManager))` from v4-periphery `src/utils/HookMiner.sol`.
- In `forge script`, CREATE2_DEPLOYER = 0x4e59b44847b379578588920cA78FbF26c0B4956C. Deploy with `new Hook{salt: salt}(...)` and `require(address == mined)`.
- In `forge test`, use `deployCodeTo` to place the hook at any address.
- `getHookPermissions()` must match the address flags exactly.
