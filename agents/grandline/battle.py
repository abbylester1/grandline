"""Battle runner: lifecycle, NAV snapshots, reconciliation and settlement.

Results come ONLY from balances and execution records, never from anything an LLM reports.
Lifecycle mirrors BattleManager.sol: CREATED -> CREWS_REGISTERED -> ACTIVE -> SETTLING -> COMPLETED.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from .graph import CrewRunner, mark_to_market, run_round_parallel
from .mocks import MockMarketData, utcnow
from .schemas import BattleRules, BattleStatus, Portfolio


class BattleError(Exception):
    pass


class SettlementBlocked(BattleError):
    """Kept for callers that catch it. Settlement no longer raises it: a halted crew is valued from the chain (see settle)."""


@dataclass
class Mismatch:
    crew_id: str
    token: str
    internal: int
    onchain: int


@dataclass
class CrewResult:
    crew_id: str
    start_nav: float
    final_nav: float
    net_return_pct: float
    max_drawdown_bps: int
    trades: int
    win_rate: float | None
    rejected: int
    risk_violations: int
    gas_and_fees_paid: float
    final_balances: dict[str, int]
    halted: bool = False  # books disagreed with the chain; valued from on-chain balances


@dataclass
class BattleResult:
    battle_id: int
    winner: str | None  # None = exact tie
    crews: dict[str, CrewResult]
    valuation_prices: dict[str, float]
    valuation_time: datetime


@dataclass
class _Crew:
    runner: CrewRunner
    balances: Callable[[], dict[str, int]]  # source of truth for on-chain balances
    snapshots: list[dict] = field(default_factory=list)


class Battle:
    def __init__(self, rules: BattleRules, market: MockMarketData, clock: Callable[[], datetime] = utcnow):
        self.rules, self.market, self.clock = rules, market, clock
        self.status = BattleStatus.CREATED
        self.crews: dict[str, _Crew] = {}
        self.mismatches: list[Mismatch] = []
        self.result: BattleResult | None = None
        self.round = 0
        # Prices frozen when the trading window closes: settlement values both crews here, not at whenever settle() is called.
        self.close_prices: dict | None = None
        # Unexplained inflows a resync set aside (crew -> token -> amount). They are never credited to the crew's score.
        self.excluded: dict[str, dict[str, int]] = {}

    # ---- lifecycle ----
    def register_crew(self, crew_id: str, runner: CrewRunner, onchain_balances: Callable[[], dict[str, int]]) -> None:
        if self.status != BattleStatus.CREATED:
            raise BattleError(f"cannot register crews in status {self.status.value}")
        if crew_id in self.crews:
            raise BattleError("crew already registered")
        if len(self.crews) >= 2:
            raise BattleError("a battle has exactly two crews")
        self.crews[crew_id] = _Crew(runner, onchain_balances)
        if len(self.crews) == 2:
            self.status = BattleStatus.CREWS_REGISTERED

    def start(self) -> None:
        if self.status != BattleStatus.CREWS_REGISTERED:
            raise BattleError(f"cannot start from {self.status.value}")
        starts = {Portfolio.model_validate(c.runner._seed["portfolio"]).start_nav for c in self.crews.values()}
        if len(starts) != 1:
            raise BattleError("crews must start with equal capital")
        self.status = BattleStatus.ACTIVE
        for cid in self.crews:
            self._snapshot_from_seed(cid)

    def run_round(self) -> list[dict]:
        if self.status != BattleStatus.ACTIVE:
            raise BattleError(f"cannot trade in status {self.status.value}")
        if self.clock() >= self.rules.end_time:
            raise BattleError("trading window has closed")
        self.round += 1
        self.market.tick()
        states = run_round_parallel([c.runner for c in self.crews.values()])
        for cid, st in zip(self.crews, states):
            self._snapshot(cid, st)
            self._reconcile(cid, st)
        return states

    def end(self) -> None:
        if self.status != BattleStatus.ACTIVE:
            raise BattleError(f"cannot end from {self.status.value}")
        if self.clock() < self.rules.end_time:
            raise BattleError("trading window has not elapsed")
        snap = self.market.snapshot(sorted(self.rules.allowed_tokens))
        self.close_prices = {"prices": dict(snap.prices), "timestamp": snap.timestamp.isoformat()}
        self.status = BattleStatus.SETTLING

    def settle(self) -> BattleResult:
        if self.status != BattleStatus.SETTLING:
            raise BattleError(f"cannot settle from {self.status.value}")
        # Final reconciliation against on-chain balances, then one shared valuation for both crews.
        for cid, c in self.crews.items():
            self._reconcile(cid, c.runner.state())
        # A crew whose books disagree with the chain is halted. It is still scored, conservatively (lower of books and chain per
        # token), and its result carries halted=True so the arena can say so.
        mismatched = {m.crew_id for m in self.mismatches}

        snap = self._valuation_snapshot()
        results: dict[str, CrewResult] = {}
        for cid, c in self.crews.items():
            st = c.runner.state()
            p = Portfolio.model_validate(st["portfolio"])
            if cid in mismatched:
                # Per token, the lower of our books and the chain: a loss the books missed counts, but an unexplained
                # inflow (e.g. tokens sent to the executor) cannot raise a halted crew's score.
                chain = self._chain(cid)
                p = p.model_copy(update={"balances": {t: min(p.balances.get(t, 0), chain.get(t, 0))
                                                      for t in set(p.balances) | set(chain)}})
            final_nav = mark_to_market(p.balances, snap.prices, st.get("gas_paid", 0.0))
            c.snapshots.append(self._snap_row(cid, self.round + 1, snap.timestamp, final_nav, p.start_nav, p.peak_nav))
            results[cid] = self._crew_result(cid, c, st, p, final_nav)
            results[cid].halted = cid in mismatched or bool(st.get("halted"))
        self.result = BattleResult(self.rules.battle_id, self._winner(results), results, snap.prices, snap.timestamp)
        self.status = BattleStatus.COMPLETED
        return self.result

    # ---- persistence (serverless: the battle is rebuilt and reloaded on every request) ----
    def dump(self) -> dict:
        """JSON-safe battle state. Providers are saved separately (see the API's engine module)."""
        return {"status": self.status.value, "round": self.round, "close_prices": self.close_prices, "excluded": {c: {t: str(v) for t, v in m.items()} for c, m in self.excluded.items()},
                "mismatches": [vars(m) | {"internal": str(m.internal), "onchain": str(m.onchain)} for m in self.mismatches],
                "crews": {cid: {"state": c.runner.state(), "snapshots": list(c.snapshots)} for cid, c in self.crews.items()}}

    def load(self, d: dict) -> None:
        """Restore into a freshly built battle with the same crews (status CREWS_REGISTERED, never started)."""
        if set(d["crews"]) != set(self.crews):
            raise BattleError("saved battle has different crews")
        self.status, self.round = BattleStatus(d["status"]), d["round"]
        self.close_prices = d.get("close_prices")
        self.excluded = {c: {t: int(v) for t, v in m.items()} for c, m in (d.get("excluded") or {}).items()}
        self.mismatches = [Mismatch(m["crew_id"], m["token"], int(m["internal"]), int(m["onchain"])) for m in d["mismatches"]]
        for cid, c in d["crews"].items():
            self.crews[cid].snapshots = list(c["snapshots"])
            if c["state"].get("round", 0) > 0 or c["state"].get("events"):
                self.crews[cid].runner.restore(c["state"])

    def _valuation_snapshot(self):
        """The prices frozen at window close; falls back to live prices only for battles saved before this existed."""
        if not self.close_prices:
            return self.market.snapshot(sorted(self.rules.allowed_tokens))
        from types import SimpleNamespace
        return SimpleNamespace(prices=dict(self.close_prices["prices"]),
                               timestamp=datetime.fromisoformat(self.close_prices["timestamp"]))

    def _chain(self, crew_id: str) -> dict[str, int]:
        """On-chain balances minus inflows a resync set aside, so only what the crew's own trades explain is counted."""
        ex = self.excluded.get(crew_id, {})
        raw = self.crews[crew_id].balances()
        return {t: b - ex.get(t, 0) for t, b in raw.items()}

    def resync(self, crew_id: str) -> None:
        """Operator recovery for a halted crew. The books absorb any loss the chain shows, but tokens that appeared on the
        executor without a trade are set aside and never credited: a resync cannot raise a crew's score, so whoever
        calls it (even a captain) cannot buy points by sending tokens to an executor."""
        if self.status != BattleStatus.ACTIVE:
            raise BattleError(f"cannot resync in status {self.status.value}")
        c = self.crews.get(crew_id)
        if c is None:
            raise BattleError("unknown crew")
        st = c.runner.state()
        if not st.get("halted"):
            raise BattleError("crew is not halted")
        raw = c.balances()
        ex = dict(self.excluded.get(crew_id, {}))
        p = Portfolio.model_validate(st["portfolio"])
        books = {}
        for t in set(raw) | set(p.balances):
            have, book = raw.get(t, 0) - ex.get(t, 0), p.balances.get(t, 0)
            books[t] = min(book, have)
            if have > book:
                ex[t] = ex.get(t, 0) + have - book
        self.excluded[crew_id] = ex
        prices = (st.get("market") or {}).get("prices") or self.market.snapshot(sorted(self.rules.allowed_tokens)).prices
        nav = mark_to_market(books, prices, st.get("gas_paid", 0.0))
        p = p.model_copy(update={"balances": books, "nav": nav, "peak_nav": p.peak_nav})
        c.runner.graph.update_state(c.runner.config, {
            "halted": False, "error": None, "round": self.round, "portfolio": p.model_dump(mode="json"),
            "events": [{"round": self.round, "crew_id": crew_id, "type": "RESYNCED",
                        "reason": "books rebased to the chain by the battle creator; unexplained inflows are not credited"}]})
        self.mismatches = [m for m in self.mismatches if m.crew_id != crew_id]

    # ---- accounting ----
    def snapshots(self, crew_id: str) -> list[dict]:
        return list(self.crews[crew_id].snapshots)

    def leaderboard(self) -> list[dict]:
        rows = []
        for cid, c in self.crews.items():
            last = c.snapshots[-1] if c.snapshots else None
            rows.append({"crew_id": cid, "nav": last["nav"] if last else None,
                         "net_return_pct": last["net_return_pct"] if last else None,
                         "max_drawdown_bps": self._max_dd(c.snapshots)})
        return sorted(rows, key=lambda r: (-(r["net_return_pct"] or 0), r["max_drawdown_bps"]))

    @staticmethod
    def _max_dd(snaps: list[dict]) -> int:
        peak, worst = 0.0, 0
        for s in snaps:
            peak = max(peak, s["nav"])
            if peak > 0:
                worst = max(worst, round((peak - s["nav"]) / peak * 10_000))
        return worst

    def _snap_row(self, cid, rnd, ts, nav, start_nav, peak) -> dict:
        return {"crew_id": cid, "round": rnd, "timestamp": ts.isoformat(), "nav": nav,
                "net_return_pct": (nav - start_nav) / start_nav * 100 if start_nav else 0.0,
                "drawdown_bps": max(0, round((max(peak, nav) - nav) / max(peak, nav) * 10_000)) if max(peak, nav) else 0}

    def _snapshot_from_seed(self, cid: str) -> None:
        p = Portfolio.model_validate(self.crews[cid].runner._seed["portfolio"])
        self.crews[cid].snapshots.append(self._snap_row(cid, 0, self.clock(), p.nav, p.start_nav, p.peak_nav))

    def _snapshot(self, cid: str, st: dict) -> None:
        p = Portfolio.model_validate(st["portfolio"])
        ts = datetime.fromisoformat((st.get("market") or {}).get("timestamp", self.clock().isoformat()).replace("Z", "+00:00"))
        self.crews[cid].snapshots.append(self._snap_row(cid, self.round, ts, p.nav, p.start_nav, p.peak_nav))

    def _reconcile(self, cid: str, st: dict) -> None:
        internal = Portfolio.model_validate(st["portfolio"]).balances
        onchain = self._chain(cid)
        found = [Mismatch(cid, t, internal.get(t, 0), onchain.get(t, 0))
                 for t in sorted(set(internal) | set(onchain)) if internal.get(t, 0) != onchain.get(t, 0)]
        self.mismatches = [m for m in self.mismatches if m.crew_id != cid] + found
        if found and not st.get("halted"):  # fail closed: stop this crew until an operator reconciles
            g = self.crews[cid].runner.graph
            g.update_state(self.crews[cid].runner.config, {
                "halted": True, "error": "reconciliation mismatch",
                "events": [{"round": st.get("round", 0), "crew_id": cid, "type": "HALTED",
                            "reason": "balances do not reconcile with on-chain state",
                            "mismatches": [vars(m) | {"internal": str(m.internal), "onchain": str(m.onchain)} for m in found]}]})

    def _crew_result(self, cid: str, c: _Crew, st: dict, p: Portfolio, final_nav: float) -> CrewResult:
        ev = st.get("events", [])
        trades = [e for e in ev if e["type"] == "TRADE_CONFIRMED"]
        rejected = [e for e in ev if e["type"] == "REJECTED"]
        navs = {s["round"]: s["nav"] for s in c.snapshots}
        wins = 0
        for t in trades:  # a trade "wins" if NAV rose from that round's end to the next snapshot
            r = t["round"]
            nxt = min((k for k in navs if k > r), default=None)
            if nxt is not None and navs[nxt] > navs[r]:
                wins += 1
        return CrewResult(
            crew_id=cid, start_nav=p.start_nav, final_nav=final_nav,
            net_return_pct=(final_nav - p.start_nav) / p.start_nav * 100,
            max_drawdown_bps=self._max_dd(c.snapshots), trades=len(trades),
            win_rate=(wins / len(trades)) if trades else None, rejected=len(rejected),
            risk_violations=sum(len(e.get("violations", [])) for e in rejected),
            gas_and_fees_paid=st.get("gas_paid", 0.0), final_balances=dict(p.balances))

    @staticmethod
    def _winner(res: dict[str, CrewResult]) -> str | None:
        a, b = sorted(res.values(), key=lambda r: (-r.net_return_pct, r.max_drawdown_bps))
        if abs(a.net_return_pct - b.net_return_pct) > 1e-9:
            return a.crew_id
        return a.crew_id if a.max_drawdown_bps < b.max_drawdown_bps else None
