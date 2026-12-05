"""Transaction status, rechecked from the chain each time a battle's transactions are read.

State machine (spec: ONCHAIN-ACTION-TRANSACTION-EXPERIENCE.md §6). Inputs are only what the node reports:
  no hash                                   -> prepared (simulation failed or never sent)
  hash, no receipt, younger than drop_after -> pending
  hash, no receipt, older than drop_after   -> dropped   (shortcut: no nonce check, so a replacement shows as dropped)
  receipt status 0                          -> reverted
  receipt, block no longer canonical        -> reorged   (back to waiting; nothing it showed is kept)
  receipt status 1, < confirmations deep    -> included
  receipt status 1, >= confirmations deep   -> confirmed
A result is `settled` (cached, never rechecked) once confirmed/reverted at full depth.
"""
from __future__ import annotations

from datetime import datetime

TOPICS = {
    "0x068b8b0118e8f5bbfd65cc5a00f677031f0e998fa52a199caddef2aba799480a": "Executed",
    "0xdeb1a02f3354619d4b9c21cd42966b53987beb20a4f8c5cdbcd09bde1abe5359": "SwapRecorded",
    "0x40e9cecb9f5f1f1c5b9c97dec2917b7ee92e57ba5563708daca94dd84ad7112f": "Swap",
    "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef": "Transfer",
}


def _int(h: str, signed_bits: int | None = None) -> int:
    v = int(h, 16)
    if signed_bits and v >= 2 ** (signed_bits - 1):
        v -= 2 ** 256 if v >= 2 ** 255 else 2 ** signed_bits
    return v


def _words(data: str) -> list[str]:
    d = data.removeprefix("0x")
    return [d[i:i + 64] for i in range(0, len(d), 64)]


def _addr(topic: str) -> str:
    return "0x" + topic[-40:]


def decode_logs(receipt: dict, symbols: dict[str, str]) -> list[dict]:
    """ABI-decode the events GRANDLINE knows (topics computed from contracts/src and v4-core). Others are listed raw."""
    out = []
    for l in receipt.get("logs", []):
        t, w = l["topics"], _words(l["data"])
        name = TOPICS.get(t[0].lower()) if t else None
        ev: dict = {"name": name or "unknown", "address": l["address"], "log_index": _int(l["logIndex"])}
        try:
            if name == "Executed":
                ev.update(battle_id=_int(t[1]), zero_for_one=bool(_int(w[0])), amount_in_requested=str(_int(w[1])),
                          amount_out=str(_int(w[2])))
            elif name == "SwapRecorded":
                ev.update(battle_id=_int(t[1]), crew_id=t[2], executor=_addr(t[3]), zero_for_one=bool(_int(w[0])),
                          amount0=str(_int(w[1], 256)), amount1=str(_int(w[2], 256)), index=_int(w[3]))
            elif name == "Swap":
                ev.update(pool_id=t[1], sender=_addr(t[2]), amount0=str(_int(w[0], 256)), amount1=str(_int(w[1], 256)),
                          sqrt_price_x96=str(_int(w[2])), liquidity=str(_int(w[3])), tick=_int(w[4], 256), fee=_int(w[5]))
            elif name == "Transfer":
                ev.update(token=symbols.get(l["address"].lower(), l["address"]), from_=_addr(t[1]), to=_addr(t[2]),
                          value=str(_int(w[0])))
        except (IndexError, ValueError):
            ev["name"] = f"{name} (undecodable)"
        out.append(ev)
    return out


def classify(tx_hash: str | None, receipt: dict | None, head: int | None, canonical_hash: str | None,
             submitted_at: datetime, now: datetime, confirmations: int, drop_after_s: int) -> dict:
    if not tx_hash:
        return {"state": "prepared", "settled": True}
    if receipt is None:
        late = (now - submitted_at).total_seconds() > drop_after_s
        return {"state": "dropped" if late else "pending", "settled": False}
    block = _int(receipt["blockNumber"])
    if canonical_hash is not None and canonical_hash.lower() != receipt["blockHash"].lower():
        return {"state": "reorged", "settled": False}
    depth = (head - block + 1) if head is not None else 0
    deep = depth >= confirmations
    if _int(receipt["status"]) != 1:
        return {"state": "reverted", "settled": deep, "confirmations": depth}
    return {"state": "confirmed" if deep else "included", "settled": deep, "confirmations": depth}


def refresh(rpc, rec: dict, now: datetime, confirmations: int, drop_after_s: int, symbols: dict[str, str]) -> dict:
    """Recheck one stored transaction record against the chain and return the updated record."""
    if rec.get("settled"):
        return rec
    h = rec.get("tx_hash")
    receipt = rpc("eth_getTransactionReceipt", h) if h else None
    head = canonical = None
    if receipt:
        head = int(rpc("eth_blockNumber"), 16)
        blk = rpc("eth_getBlockByNumber", receipt["blockNumber"], False)
        canonical = blk["hash"] if blk else None
    st = classify(h, receipt, head, canonical, datetime.fromisoformat(rec["submitted_at"]), now, confirmations, drop_after_s)
    rec = {**rec, **st, "checked_at": now.isoformat()}
    if receipt and st["state"] != "reorged":
        gas_used, price = _int(receipt["gasUsed"]), _int(receipt.get("effectiveGasPrice", "0x0"))
        rec.update(block_number=_int(receipt["blockNumber"]), block_hash=receipt["blockHash"],
                   transaction_index=_int(receipt["transactionIndex"]), from_=receipt["from"], to=receipt["to"],
                   gas_used=gas_used, effective_gas_price=str(price), gas_cost_wei=str(gas_used * price),
                   logs=decode_logs(receipt, symbols))
        sr = next((e for e in rec["logs"] if e["name"] == "SwapRecorded"), None)
        if sr:
            rec["onchain_execution_id"] = f"{sr['battle_id']}:{sr['crew_id']}:{sr['index']}"
    elif st["state"] == "reorged":  # forget everything the orphaned receipt said
        for k in ("block_number", "block_hash", "transaction_index", "gas_used", "effective_gas_price",
                  "gas_cost_wei", "logs", "onchain_execution_id"):
            rec.pop(k, None)
    return rec
