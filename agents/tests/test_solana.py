from grandline.schemas import ExecutionStatus, TradeProposal
from grandline.solana import FakeJupiter, SolanaExecutor


def proposal(minimum="90"):
    return TradeProposal(action="SWAP", token_in="USDC", token_out="SOL", amount_in="100",
                         minimum_amount_out=minimum, slippage_bps=50)


def test_jupiter_route_is_submitted_only_after_minimum_output_check():
    jupiter = FakeJupiter(amount_out=100)
    result = SolanaExecutor(jupiter, {"USDC", "SOL"}).execute(proposal(), 1, "crew")
    assert result.status is ExecutionStatus.CONFIRMED
    assert result.tx_hash == "solana-signature"
    assert jupiter.submitted == ["unsigned-route"]


def test_jupiter_route_rejects_insufficient_output_without_submission():
    jupiter = FakeJupiter(amount_out=89)
    result = SolanaExecutor(jupiter, {"USDC", "SOL"}).execute(proposal(), 1, "crew")
    assert result.status is ExecutionStatus.FAILED
    assert result.error == "InsufficientOutput"
    assert jupiter.submitted == []


def test_jupiter_route_rejects_tokens_outside_market_allowlist():
    jupiter = FakeJupiter(amount_out=100)
    trade = proposal().model_copy(update={"token_out": "BONK"})
    result = SolanaExecutor(jupiter, {"USDC", "SOL"}).execute(trade, 1, "crew")
    assert result.status is ExecutionStatus.FAILED
    assert result.error == "token not allowed"
    assert jupiter.quoted == []


def test_submission_without_signature_remains_pending():
    jupiter = FakeJupiter(amount_out=100, signature="")
    result = SolanaExecutor(jupiter, {"USDC", "SOL"}).execute(proposal(), 1, "crew")
    assert result.status is ExecutionStatus.PENDING
    assert result.tx_hash is None
