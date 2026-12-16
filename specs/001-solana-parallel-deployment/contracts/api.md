# API Contract: Chain-Aware GRANDLINE Deployment

## Deployment discovery

`GET /deployments`

Returns enabled deployments and the user-facing configuration needed before creating or joining a battle.

```json
{
  "deployments": [
    {
      "key": "base-sepolia",
      "chain_type": "ethereum",
      "chain_id": 84532,
      "display_name": "Base Sepolia",
      "enabled": true,
      "explorer_tx_base_url": "https://sepolia.basescan.org/tx/"
    },
    {
      "key": "solana-devnet",
      "chain_type": "solana",
      "chain_id": "devnet",
      "display_name": "Solana Devnet",
      "enabled": true,
      "explorer_tx_base_url": "https://explorer.solana.com/tx/"
    }
  ]
}
```

## Workflow discovery

`GET /workflows?deployment_key=solana-devnet`

Returns selectable workflows, descriptions, and versions. A workflow unavailable for a deployment must not be returned as selectable.

## Battle creation

`POST /battles`

The request must include `deployment_key`, `market_id`, starting capital, duration, and risk limits. The response includes the immutable deployment selection.

```json
{
  "deployment_key": "solana-devnet",
  "market_id": "solana-sol-usdc",
  "starting_capital": "1000000",
  "duration_seconds": 300,
  "max_trade": "200000"
}
```

## Crew workflow selection

`POST /battles/{battle_id}/crews`

```json
{
  "crew_id": "red-tide",
  "workflow_key": "momentum",
  "workflow_version": "1"
}
```

The request is rejected after the battle starts or when the workflow is unavailable for the selected deployment.

## Trade lifecycle

`GET /battles/{battle_id}/events`

Events must expose deployment, workflow, execution state, and chain evidence without requiring clients to parse route internals.

`GET /battles/{battle_id}/transactions`

Each transaction record includes `chain_type`, `chain_id`, `transaction_signature` or `tx_hash`, `state`, `settled`, and an explorer URL.

## Compatibility

Existing Base API consumers remain valid. New chain-aware fields are additive, and Base responses retain their current transaction hash and explorer semantics.
