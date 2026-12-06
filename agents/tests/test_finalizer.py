from grandline.onchain import ChainFinalizer

KEY = "0x" + "11" * 32
W, H = b"\x01" * 32, b"\x02" * 32
MANAGER = "0x" + "22" * 20


class FakeChain:
    """Just enough of a node to walk statusOf: ACTIVE(2) -> SETTLING(3) -> COMPLETED(4)."""

    def __init__(self, status, end_reverts=False):
        self.status, self.end_reverts, self.sent = status, end_reverts, []

    def __call__(self, method, *params):
        if method == "eth_call":
            data = params[0]["data"]
            if data.startswith(fin.STATUS):
                return hex(self.status)
            if data.startswith(fin.END) and self.end_reverts:
                from grandline.onchain import RpcError
                raise RpcError({"message": "WindowNotElapsed"})
            return "0x"
        if method == "eth_estimateGas":
            return hex(100_000)
        if method in ("eth_getTransactionCount", "eth_maxPriorityFeePerGas"):
            return hex(1)
        if method == "eth_getBlockByNumber":
            return {"baseFeePerGas": hex(10)}
        if method == "eth_sendRawTransaction":
            self.sent.append(params[0])
            self.status += 1  # each admin call advances the on-chain status by one
            return "0x" + f"{len(self.sent):064x}"
        if method == "eth_getTransactionReceipt":
            return {"status": "0x1"}
        raise AssertionError(method)


def make(status, **kw):
    global fin
    chain = FakeChain(status, **kw)
    fin = ChainFinalizer(chain, 84532, KEY, MANAGER, poll=0)
    return fin, chain


def test_finalize_ends_then_completes_an_active_battle():
    f, chain = make(2)
    assert len(f.finalize(7, W, H)) == 2 and chain.status == 4


def test_finalize_only_completes_a_battle_already_settling_and_is_a_noop_when_done():
    f, chain = make(3)
    assert len(f.finalize(7, W, H)) == 1 and chain.status == 4
    assert f.finalize(7, W, H) == []


def test_finalize_does_not_send_when_the_window_has_not_elapsed():
    import pytest
    from grandline.onchain import RpcError
    f, chain = make(2, end_reverts=True)
    with pytest.raises(RpcError):
        f.finalize(7, W, H)
    assert chain.sent == []  # the simulation caught it: no gas spent


def test_finalize_sends_the_winner_and_result_hash_to_the_contract():
    from eth_account import Account
    from eth_account.typed_transactions import TypedTransaction  # noqa: F401
    f, chain = make(3)
    f.finalize(7, W, H)
    raw = bytes.fromhex(chain.sent[0].removeprefix("0x"))
    assert (W + H).hex().encode() in raw.hex().encode() or W + H in raw  # calldata carries both words, in order


def test_finalize_rejects_malformed_commitments():
    import pytest
    f, _ = make(3)
    with pytest.raises(ValueError):
        f.finalize(7, b"short", H)
