from grandline.schemas import ExecutionStatus, TradeProposal
from grandline.solana import SolanaSimulationExecutor


def test_solana_simulation_executor_is_confirmed_without_network_calls():
    executor = SolanaSimulationExecutor({"USDC", "SOL"}, {"USDC": 100, "SOL": 0})
    proposal = TradeProposal(action="SWAP", token_in="USDC", token_out="SOL", amount_in="25",
                             minimum_amount_out="25", slippage_bps=50)
    result = executor.execute(proposal, 7, "crew-a")
    assert result.status is ExecutionStatus.CONFIRMED
    assert result.tx_hash == "solana-sim-7-1"
    assert executor.chain == {"USDC": 75, "SOL": 25}


def test_solana_simulation_rejects_unknown_tokens():
    executor = SolanaSimulationExecutor({"USDC", "SOL"})
    proposal = TradeProposal(action="SWAP", token_in="USDC", token_out="BONK", amount_in="1",
                             minimum_amount_out="1", slippage_bps=50)
    result = executor.execute(proposal, 7, "crew-a")
    assert result.status is ExecutionStatus.FAILED
    assert result.error == "token not allowed"
