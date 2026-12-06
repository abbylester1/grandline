#!/usr/bin/env bash
# Demo take B: fresh pool + two executors + a started battle, one keystore prompt.
# Run from contracts/ AFTER ReclaimBattles. Add --broadcast to send; without it this only simulates.
set -euo pipefail
export BATTLE_MANAGER=0xF08b5da9aB8456CeD1e680aDD9C11D158E41b01e HOOK=0xF83c4615045a1a6801abB4119fcbbD4e743b40C0
export USDC=0x036CbD53842c5426634e7929541eC2318f3dCF7e WETH=0x4200000000000000000000000000000000000006
export OPERATOR=0x7E7efF433CF86b284DA680a16B978152FC882e64
export CREW_A_ID=fbc888d00c7d4619b746117ce519d273 CREW_B_ID=8c4a0d9e019543e1abd6ebede44ef9fd   # Red Tide, Blue Horizon (API ids)
export POOL_FEE=500 USDC_PER_WETH=2000          # new fee tier = new pool id
export LIQ_USDC=3600000 LIQ_WETH=1800000000000000   # 3.6 USDC + 0.0018 WETH: all the deployer can spare
export STARTING_USDC=7000000                    # 7 USDC per crew, same as before
export MAX_USDC_IN=250000 MAX_WETH_IN=100000000000000   # 0.25 USDC / 0.0001 WETH per swap: keep the thin pool alive
export DURATION=3600 START=true
exec ~/.foundry/bin/forge script script/SetupBattle.s.sol --rpc-url https://sepolia.base.org --account deployer "$@"
