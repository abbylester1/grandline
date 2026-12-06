"""Preset strategies for demo crews. Pure rules: no LLM, no API key.

A captain picks one preset per crew. The Navigator's signal and the Trader's size come from it; the Riskmaster is
deterministic and judges every preset the same way, so a preset can only ever propose, never bypass a rule.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .mocks import MockLLM, pct


@dataclass(frozen=True)
class Preset:
    key: str
    label: str
    blurb: str
    buys: Callable[[float], bool]  # momentum of the risk asset -> enter?
    size_divisor: int  # trade this fraction (1/n) of the balance, capped at the battle's max trade
    stance: str  # words for the Navigator's reasoning line
    first_trade_oversized: bool = False  # deliberately too big once, so a demo shows a Riskmaster rejection


PRESETS: dict[str, Preset] = {p.key: p for p in (
    Preset("momentum", "Momentum", "Follows the move: buys when the pool is rising and keeps pressing.",
           lambda m: m >= 0, 5, "momentum"),
    Preset("contrarian", "Contrarian", "Fades the crowd: buys dips and quiet stretches, waits for others to overreach.",
           lambda m: m <= 0, 5, "contrarian", first_trade_oversized=True),
    Preset("cautious", "Cautious", "Waits for a mild, steady rise and trades small.",
           lambda m: 0 < m <= 0.03, 10, "cautious"),
)}
DEFAULT_ORDER = ("momentum", "contrarian")  # a crew with no chosen preset gets one by its seat in the battle


def preset_for(key: str | None, seat: int = 0) -> Preset:
    """The chosen preset; anything unknown or unset falls back by seat so a battle always runs."""
    return PRESETS.get(key or "", PRESETS[DEFAULT_ORDER[seat % len(DEFAULT_ORDER)]])


class PresetLLM(MockLLM):
    """Drop-in for the LLM client: answers each agent role from a preset's rules."""

    def __init__(self, preset: Preset, clock):
        super().__init__(clock=clock)
        self.preset, self.n = preset, 0

    def _navigator(self, p):
        mom = p["market"]["momentum"].get(self.risk_asset, 0.0)
        buy = self.preset.buys(mom)
        out = super()._navigator({**p, "market": {**p["market"], "momentum": {self.risk_asset: 0.05 if buy else 0.0}}})
        out["reasoning"] = f"{self.preset.stance}: {self.risk_asset} momentum {pct(mom)}, " + ("entering" if buy else "standing aside")
        return out

    def _trader(self, p):
        self.n += 1
        cap = p["max_trade_amount"]
        if self.preset.first_trade_oversized and self.n == 1:
            amount = min(p["balance_in"], cap * 3)
        else:
            amount = min(p["balance_in"] // self.preset.size_divisor, cap)
        return {"amount_in": str(amount), "slippage_bps": 50}

    def dump_state(self) -> dict:
        return {**super().dump_state(), "n": self.n}

    def load_state(self, d: dict) -> None:
        super().load_state(d)
        self.n = d["n"]
