# Hedera reference (fetched from official docs)

Sources: docs.hedera.com Agent Kit (Python) plugins page; hashgraph/hedera-agent-kit-py. Python package on PyPI: `hedera-agent-kit` (uses `hiero_sdk_python`); LangChain v1 integration via `HederaLangchainToolkit`. Fetched 2026-12-05.

Doc style rules from Hedera: say "Hedera mainnet/testnet" in lowercase, "HBAR" singular, JS SDK is `@hiero-ledger/sdk`, EVM accounts use ECDSA keys.

## Plugins and tools (Python)
- core_account_plugin: TRANSFER_HBAR_TOOL, approve/delete HBAR allowance, TRANSFER_HBAR_WITH_ALLOWANCE, CREATE/UPDATE/DELETE_ACCOUNT, token and NFT allowances
- core_account_query_plugin: account info, HBAR balance, token balances
- core_consensus_plugin (HCS): create topic, submit message, update/delete topic
- core_token_plugin (HTS): create/mint fungible and NFT, associate, airdrop, transfer with allowance
- core_evm_plugin: deploy/interact ERC-20 and ERC-721
- query plugins: consensus, token, transaction, misc

## Gap for the DeFi track
The core plugins list no DEX/DeFi tool (for example SaucerSwap). The Smartest DeFi Agent action likely needs a custom tool or a contract call via core_evm_plugin. Check the full HEDERAPLUGINS.md and the Hedera prize brief for what counts as a DeFi action.

## Fits GRANDLINE
- Agent account: CREATE_ACCOUNT_TOOL
- Paid input and revenue: TRANSFER_HBAR_TOOL, plus balance and transaction queries for the ledger
- Optional audit trail: HCS topic and SUBMIT_TOPIC_MESSAGE_TOOL
