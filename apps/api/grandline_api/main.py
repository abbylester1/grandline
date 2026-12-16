from __future__ import annotations

import json
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from grandline.battle import Battle, BattleError, SettlementBlocked
from grandline.graph import UNIT
from grandline.presets import PRESETS
from grandline.schemas import BattleRules, BattleStatus
from grandline_ens.names import InvalidName
from grandline_ens.reader import EnsReader, discover_agent, discover_crew, verify_captain

from .auth import TokenVerifier, current_user, get_store
from .engine import EngineFactory, MockEngineFactory, dump_engine, load_engine
from .events import lifecycle, normalize_round, scrub
from .txwatch import refresh
from .store import MemoryStore, Store

ROLES = ("navigator", "trader", "riskmaster")
# Action feed format version; bumping it rebuilds every battle's feed from engine state on its next save.
FEED = "v3"
MAX_OPEN_BATTLES = 5  # battles one account may have unfinished at once
MAX_CREWS = 25  # crews one captain may create
TX_RECHECK_SECONDS = 5  # public reads never re-ask the chain about a transaction more often than this
LOCK_TTL = 120  # seconds; longer than one function invocation, so a crashed request cannot hold a battle forever


class CrewCreate(BaseModel):
    crew_name: str = Field(min_length=1, max_length=60)
    emblem: str | None = None
    strategy: str | None = None  # a key of grandline.presets.PRESETS; unset = chosen by seat


class BattleCreate(BaseModel):
    chain_id: int = 84532
    deployment_key: str | None = None
    pool_id: str = Field(min_length=1)
    allowed_tokens: list[str] = ["WETH", "USDC"]
    starting_capital_usdc: int = Field(gt=0, le=1_000_000)
    duration_seconds: int = Field(gt=0, le=7 * 24 * 3600)
    max_trade_usdc: int = Field(gt=0)
    max_slippage_bps: int = Field(ge=0, le=10_000, default=100)
    max_drawdown_bps: int = Field(ge=0, le=10_000, default=2000)
    max_daily_loss_bps: int = Field(ge=0, le=10_000, default=1500)
    quote_ttl_seconds: int = Field(gt=0, default=30)


class EnsClaim(BaseModel):
    name: str


# Captain pictures: the six painted characters and the two crew emblems (files live in apps/web/public/brand).
AVATARS = {f"{r}-{x}" for r in ("navigator", "trader", "riskmaster") for x in ("a", "b")} | {"crew-a", "crew-b"}


class AvatarChoice(BaseModel):
    avatar: str


class RegisterCrew(BaseModel):
    crew_id: str


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_app(verifier: TokenVerifier, store: Store | None = None, factory: EngineFactory | None = None,
               ens: EnsReader | None = None, clock: Callable[[], datetime] = utcnow,
               cors_origins: list[str] | None = None, round_interval_seconds: int | None = None,
               max_catchup_rounds: int = 5, settle_grace_seconds: int = 600) -> FastAPI:
    """`round_interval_seconds`: when set, reading a battle first runs any rounds that are due (one per interval
    since start). This replaces a scheduler, which Vercel's Hobby plan cannot run more than once a day."""
    app = FastAPI(title="GRANDLINE API")
    if cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["*"], allow_headers=["*"])
    app.state.store = store if store is not None else MemoryStore()
    app.state.verifier = verifier
    app.state.factory = factory or MockEngineFactory()
    app.state.clock = clock
    app.state.ens = ens

    def deployment_rows() -> list[dict]:
        return [
            {"key": "base-sepolia", "chain_type": "ethereum", "chain_id": 84532,
             "display_name": "Base Sepolia", "enabled": True,
             "explorer_tx_base_url": os.environ.get("NEXT_PUBLIC_EXPLORER_TX_URL", "https://sepolia.basescan.org/tx/")},
            {"key": "solana-devnet", "chain_type": "solana", "chain_id": os.environ.get("SOLANA_CLUSTER", "devnet"),
             "display_name": "Solana Devnet", "enabled": bool(os.environ.get("SOLANA_RPC_URL")),
             "explorer_tx_base_url": os.environ.get("SOLANA_EXPLORER_TX_URL", "https://explorer.solana.com/tx/")},
        ]

    # ---------- helpers ----------
    def battle_or_404(s: Store, battle_id: int) -> dict:
        row = s.get(f"battle:{battle_id}")
        if not row:
            raise HTTPException(404, "battle not found")
        return row

    @app.get("/deployments")
    def list_deployments():
        return {"deployments": deployment_rows()}

    def crew_or_404(s: Store, crew_id: str) -> dict:
        crew = s.get(f"crew:{crew_id}")
        if not crew:
            raise HTTPException(404, "crew not found")
        return crew

    def require_creator(row: dict, user: dict) -> None:
        if row["creator_id"] != user["id"]:
            raise HTTPException(403, "only the battle creator can do this")

    def rules_for(row: dict) -> BattleRules:
        cfg = row["risk_configuration"]
        return BattleRules(
            battle_id=row["id"], status=BattleStatus.ACTIVE, start_time=datetime.fromisoformat(row["start_time"]),
            end_time=datetime.fromisoformat(row["end_time"]), allowed_tokens=frozenset(cfg["allowed_tokens"]),
            pool_id=row["pool_id"], max_trade_amount=cfg["max_trade_usdc"] * UNIT, max_slippage_bps=cfg["max_slippage_bps"],
            max_drawdown_bps=cfg["max_drawdown_bps"], max_daily_loss_bps=cfg["max_daily_loss_bps"],
            quote_ttl_seconds=cfg["quote_ttl_seconds"])

    def build_engine(row: dict) -> Battle:
        starting = {"USDC": int(row["starting_capital"]), "WETH": 0}
        return app.state.factory.build(rules_for(row), [c["crew_id"] for c in row["crews"]], starting, app.state.clock)

    def saved_engine(s: Store, battle_id: int) -> dict | None:
        return s.get(f"engine:{battle_id}")

    @contextmanager
    def battle_lock(s: Store, battle_id: int, wait: bool):
        key = f"lock:battle:{battle_id}"
        token = s.acquire(key, LOCK_TTL)
        if not token:
            if wait:
                raise HTTPException(409, "battle is busy, retry")
            yield False
            return
        try:
            yield True
        finally:
            s.release(key, token)

    def open_engine(s: Store, row: dict) -> Battle:
        d = saved_engine(s, row["id"])
        if d is None:
            raise HTTPException(409, "battle engine not running")
        return load_engine(build_engine(row), d["engine"])

    def save_engine(s: Store, row: dict, eng: Battle) -> None:
        """Save the engine, and record new trades/proposals since the last save (marks make this idempotent)."""
        prev = saved_engine(s, row["id"]) or {}
        marks = prev.get("marks", {})
        # Separate marker for the action feed, so battles saved before the feed existed backfill on their next save.
        fmarks = prev.get(f"feed_marks_{FEED}", {})
        for cid, c in eng.crews.items():
            events = c.runner.state().get("events", [])
            new = events[marks.get(cid, 0):]
            marks[cid] = len(events)
            fnew = events[fmarks.get(cid, 0):]
            fmarks[cid] = len(events)
            by_round: dict[int, dict] = {}
            for e in new:
                by_round.setdefault(e["round"], {})[e["type"]] = e
            snaps = {x["round"]: x for x in c.snapshots}
            for rnd in sorted({e["round"] for e in fnew}):
                evs, txs = normalize_round(row["id"], cid, rnd, [e for e in fnew if e["round"] == rnd], snaps.get(rnd),
                                           row["chain_id"], chain_meta()["executors"].get(cid), app.state.clock())
                for e in evs:
                    s.rpush(f"battle_events:{FEED}:{row['id']}", e)
                for t in txs:
                    s.set(f"battle_tx:{FEED}:{row['id']}:{t['execution_id']}", t)
                    s.rpush(f"battle_txids:{FEED}:{row['id']}", t["execution_id"])
            for rnd, ev in by_round.items():
                if "PROPOSAL" in ev:
                    decision = ev.get("APPROVED") or ev.get("REJECTED") or {}
                    prop = {k: v for k, v in ev["PROPOSAL"].items() if k not in ("round", "crew_id", "type")}
                    s.rpush(f"crew_proposals:{cid}", {
                        "battle_id": row["id"], "round": rnd, "signal": ev.get("SIGNAL"), "proposal": prop,
                        "decision": {"decision": "APPROVE" if "APPROVED" in ev else "REJECT", "reason": decision.get("reason")},
                        "rejection_reason": ev["REJECTED"]["reason"] if "REJECTED" in ev else None})
                if "TRADE_CONFIRMED" in ev:
                    t = ev["TRADE_CONFIRMED"]
                    s.rpush(f"crew_trades:{cid}", {
                        "tx_hash": t["tx_hash"], "battle_id": row["id"], "round": rnd, "token_in": t["token_in"],
                        "token_out": t["token_out"], "amount_in": t["amount_in"], "amount_out": t["amount_out"],
                        "gas_cost": t["gas_cost"], "status": "CONFIRMED", "timestamp": app.state.clock().isoformat()})
        s.set(f"engine:{row['id']}", {"engine": dump_engine(eng), "marks": marks, f"feed_marks_{FEED}": fmarks})

    def due_rounds(row: dict, done: int) -> int:
        start, end = datetime.fromisoformat(row["start_time"]), datetime.fromisoformat(row["end_time"])
        now = min(app.state.clock(), end - timedelta(microseconds=1))
        return max(0, int((now - start).total_seconds() // round_interval_seconds) - done)

    def close_window(s: Store, row: dict, eng: Battle) -> None:
        """Trading closed: freeze the valuation prices and move to SETTLING."""
        eng.end()
        if round_interval_seconds:  # rounds nobody was watching for cannot be run after the chain closes trading
            row["rounds_missed"] = max(0, row["risk_configuration"]["duration_seconds"] // round_interval_seconds - eng.round)
        save_engine(s, row, eng)
        row["status"] = "SETTLING"
        s.rpush(f"battle_events:{FEED}:{row['id']}", lifecycle(row["id"], "battle_settling", "Trading closed; settling", app.state.clock()))
        s.set(f"battle:{row['id']}", row)

    def finish(s: Store, row: dict, eng: Battle, chain: bool = False) -> dict:
        res = eng.settle()
        save_engine(s, row, eng)
        row["status"], row["winner_crew_id"] = "COMPLETED", res.winner
        row["result"] = {"winner": res.winner, "valuation_prices": res.valuation_prices,
                         "valuation_time": res.valuation_time.isoformat(),
                         "crews": {k: {**vars(v), "final_balances": {t: str(b) for t, b in v.final_balances.items()}}
                                   for k, v in res.crews.items()}}
        for bc in row["crews"]:
            bc["final_balance"] = str(res.crews[bc["crew_id"]].final_balances.get("USDC", 0))
        row["result_hash"] = result_hash(row["result"])
        s.rpush(f"battle_events:{FEED}:{row['id']}", lifecycle(row["id"], "battle_completed", "Final valuation done; winner decided",
                                                        app.state.clock(), {"winner": res.winner}))
        s.set(f"battle:{row['id']}", row)  # the result is saved before any chain call, so a slow or failed one cannot lose it
        if chain:
            chain_finalize(row)
            s.set(f"battle:{row['id']}", row)
        return row["result"]

    def result_hash(result: dict) -> str:
        """keccak256 of the canonical result JSON. Published here and committed on-chain, so a reader can recompute it from
        /battles/{id}/leaderboard and compare it with BattleManager.resultOf."""
        from eth_utils import keccak
        return "0x" + keccak(text=json.dumps(result, sort_keys=True, separators=(",", ":"))).hex()

    def chain_finalize(row: dict) -> None:
        """Optional: close the on-chain battle too, so executor funds unlock without a manual admin step.
        Off unless GRANDLINE_CHAIN_ADMIN_KEY and GRANDLINE_MANAGER_ADDRESS are set. Never blocks the app's own settlement."""
        e, meta = os.environ, chain_meta()
        key, manager, ob = e.get("GRANDLINE_CHAIN_ADMIN_KEY"), e.get("GRANDLINE_MANAGER_ADDRESS"), meta["onchain_battles"].get(str(row["id"]))
        if not (key and manager and ob and meta["rpc"] and execution_mode() == "onchain"):
            return
        try:
            from grandline.onchain import ChainFinalizer, Rpc
            from eth_utils import keccak
            winner = keccak(text=row["winner_crew_id"]) if row["winner_crew_id"] else bytes(32)  # on-chain crewId = keccak256(api id)
            hashes = ChainFinalizer(Rpc(meta["rpc"]), row["chain_id"], key, manager, timeout=40).finalize(
                int(ob), winner, bytes.fromhex(row["result_hash"].removeprefix("0x")))
            row["chain_finalize"] = {"ok": True, "tx": hashes}
        except Exception as exc:  # the app result stands; the admin can still finish the chain side by hand
            row["chain_finalize"] = {"ok": False, "error": type(exc).__name__}

    def settle_overdue(s: Store, row: dict) -> None:
        """A battle must not hang on its creator: close the window when it ends, settle after a grace period."""
        now, end = app.state.clock(), datetime.fromisoformat(row["end_time"])
        if row["status"] == "ACTIVE" and now >= end:
            stage = "close"
        elif row["status"] == "SETTLING" and now >= end + timedelta(seconds=settle_grace_seconds):
            stage = "settle"
        else:
            return
        with battle_lock(s, row["id"], wait=False) as got:
            if not got:
                return
            row.update(s.get(f"battle:{row['id']}") or row)  # another request may have moved it on already
            try:
                eng = open_engine(s, row)
                if stage == "close" and row["status"] == "ACTIVE":
                    close_window(s, row, eng)
                elif row["status"] == "SETTLING":
                    finish(s, row, eng)
            except Exception:  # noqa: BLE001
                # Anything can fail here (market down, pool at its price limit, chain RPC): a read must never turn into a
                # 500 because a background close/settle could not run. The creator can still act, and the next read retries.
                pass

    def advance(s: Store, row: dict) -> None:
        """Lazy scheduler: run rounds that are due. Never blocks a read; another request may already be advancing."""
        if row.get("end_time") and row["status"] in ("ACTIVE", "SETTLING"):
            settle_overdue(s, row)
        if not round_interval_seconds or row["status"] != "ACTIVE" or app.state.clock() >= datetime.fromisoformat(row["end_time"]):
            return
        d = saved_engine(s, row["id"])
        if d is None or due_rounds(row, d["engine"]["battle"]["round"]) == 0:
            return
        with battle_lock(s, row["id"], wait=False) as got:
            if not got:
                return
            eng = open_engine(s, row)
            # Capped so one request finishes well inside the function time limit; later reads catch up the rest.
            for _ in range(min(due_rounds(row, eng.round), max_catchup_rounds)):
                eng.run_round()
            save_engine(s, row, eng)

    def leaderboard_rows(s: Store, row: dict) -> list[dict]:
        d = saved_engine(s, row["id"])
        if not d:
            return []
        rows = []
        for cid, c in d["engine"]["battle"]["crews"].items():
            snaps = c["snapshots"]
            last = snaps[-1] if snaps else None
            rows.append({"crew_id": cid, "nav": last["nav"] if last else None,
                         "net_return_pct": last["net_return_pct"] if last else None,
                         "max_drawdown_bps": Battle._max_dd(snaps)})
        return sorted(rows, key=lambda r: (-(r["net_return_pct"] or 0), r["max_drawdown_bps"]))

    def latest_crew_state(s: Store, crew_id: str) -> tuple[dict, dict] | None:
        """(crew state, snapshots holder) from the most recent battle this crew entered that has an engine."""
        for bid in reversed(s.lrange(f"crew_battles:{crew_id}")):
            d = saved_engine(s, bid)
            if d and crew_id in d["engine"]["battle"]["crews"]:
                return d["engine"]["battle"]["crews"][crew_id]["state"], d["engine"]["battle"]["crews"][crew_id]
        return None

    # ---------- crews ----------
    @app.get("/strategies")
    def list_strategies():
        return [{"key": p.key, "label": p.label, "blurb": p.blurb} for p in PRESETS.values()]

    @app.get("/workflows")
    def list_workflows(deployment_key: str | None = None):
        valid = {"base-sepolia", "solana-devnet"}
        if deployment_key and deployment_key not in valid:
            raise HTTPException(404, "deployment not found")
        return [{"key": p.key, "label": p.label, "blurb": p.blurb, "version": "1",
                 "deployment_keys": sorted(valid)} for p in PRESETS.values()]

    @app.post("/crews", status_code=201)
    def create_crew(body: CrewCreate, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        if body.strategy is not None and body.strategy not in PRESETS:
            raise HTTPException(422, f"unknown strategy; choose one of {sorted(PRESETS)}")
        if len(s.lrange(f"captain_crews:{user['id']}")) >= MAX_CREWS:
            raise HTTPException(429, f"you already have {MAX_CREWS} crews")
        preset = body.strategy or "default"
        crew = {"id": uuid.uuid4().hex, "captain_id": user["id"], "crew_name": body.crew_name, "emblem": body.emblem,
                "agent_configuration": {"preset": preset},
                "agents": [{"agent_role": r, "status": "IDLE", "configuration": {"preset": preset},
                            "hedera_account_id": None} for r in ROLES]}
        s.set(f"crew:{crew['id']}", crew)
        s.rpush(f"captain_crews:{user['id']}", crew["id"])
        return {"id": crew["id"], "crew_name": crew["crew_name"], "captain_id": user["id"], "agents": list(ROLES)}

    @app.get("/crews/{crew_id}/agents")
    def crew_agents(crew_id: str, s: Store = Depends(get_store)):
        crew = crew_or_404(s, crew_id)
        latest: dict[str, dict] = {}
        found = latest_crew_state(s, crew_id)
        if found:
            st = found[0]
            evs = st.get("events", [])
            kinds = {"navigator": ("SIGNAL", "AGENT_ERROR"), "trader": ("PROPOSAL", "NO_TRADE", "EXECUTION_FAILED"),
                     "riskmaster": ("APPROVED", "REJECTED", "BLOCKED_AT_EXECUTOR")}
            for role, ks in kinds.items():
                hit = [e for e in evs if e["type"] in ks]
                latest[role] = {"last_event": hit[-1] if hit else None, "halted": bool(st.get("halted"))}
        return [{"role": a["agent_role"], "status": "HALTED" if latest.get(a["agent_role"], {}).get("halted") else a["status"],
                 "last_event": latest.get(a["agent_role"], {}).get("last_event"), "hedera_account_id": a["hedera_account_id"]}
                for a in crew["agents"]]

    @app.get("/crews/{crew_id}/trades")
    def crew_trades(crew_id: str, s: Store = Depends(get_store)):
        return {"trades": [{k: v for k, v in t.items() if k != "timestamp"} for t in s.lrange(f"crew_trades:{crew_id}")],
                "proposals": s.lrange(f"crew_proposals:{crew_id}")}

    @app.get("/crews/{crew_id}/portfolio")
    def crew_portfolio(crew_id: str, s: Store = Depends(get_store)):
        found = latest_crew_state(s, crew_id)
        if not found:
            raise HTTPException(404, "no portfolio for crew")
        st, holder = found
        p = st["portfolio"]
        return {"crew_id": crew_id, "balances": p["balances"], "nav": p["nav"], "start_nav": p["start_nav"],
                "net_return_pct": (p["nav"] - p["start_nav"]) / p["start_nav"] * 100, "halted": bool(st.get("halted")),
                "snapshots": list(holder["snapshots"])}

    # ---------- battles ----------
    @app.post("/battles", status_code=201)
    def create_battle(body: BattleCreate, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        deployment_key = body.deployment_key or ("base-sepolia" if body.chain_id == 84532 else None)
        available = {d["key"]: d for d in deployment_rows()}
        if deployment_key not in available or not available[deployment_key]["enabled"]:
            raise HTTPException(422, "selected deployment is unavailable")
        qkey = f"lock:quota:{user['id']}"  # the count and the append are one step, so parallel requests cannot slip past the cap
        qtoken = s.acquire(qkey, 10)
        if not qtoken:
            raise HTTPException(409, "busy, retry")
        try:
            open_now = [r for r in (s.get(f"battle:{b}") for b in s.lrange(f"creator_battles:{user['id']}"))
                        if r and r["status"] != "COMPLETED"]
            if len(open_now) >= MAX_OPEN_BATTLES:
                raise HTTPException(429, f"you already have {MAX_OPEN_BATTLES} unfinished battles; finish one first")
            bid = s.incr("seq:battle")
            row = {"id": bid, "creator_id": user["id"], "status": "CREATED", "deployment_key": deployment_key,
                   "chain_id": body.chain_id, "pool_id": body.pool_id,
                   "starting_capital": str(body.starting_capital_usdc * UNIT), "start_time": None, "end_time": None,
                   "risk_configuration": body.model_dump(), "winner_crew_id": None, "result": None, "crews": []}
            s.set(f"battle:{bid}", row)
            s.rpush(f"creator_battles:{user['id']}", bid)
        finally:
            s.release(qkey, qtoken)
        s.rpush("battles", bid)
        return {"id": bid, "status": row["status"], "deployment_key": deployment_key}

    @app.post("/battles/{battle_id}/crews")
    def register_crew(battle_id: int, body: RegisterCrew, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            crew = crew_or_404(s, body.crew_id)
            if crew["captain_id"] != user["id"]:
                raise HTTPException(403, "you are not this crew's captain")
            if row["status"] != "CREATED":
                raise HTTPException(409, f"battle is {row['status']}")
            existing = row["crews"]
            if any(bc["crew_id"] == crew["id"] for bc in existing):
                raise HTTPException(409, "crew already registered")
            if any(s.get(f"crew:{bc['crew_id']}")["captain_id"] == user["id"] for bc in existing):
                raise HTTPException(409, "a captain cannot enter both sides of a battle")
            existing.append({"crew_id": crew["id"], "starting_balance": row["starting_capital"], "final_balance": None})
            if len(existing) == 2:
                row["status"] = "CREWS_REGISTERED"
            s.set(f"battle:{battle_id}", row)
            s.rpush(f"crew_battles:{crew['id']}", battle_id)
        return {"battle_id": battle_id, "status": row["status"], "crews": len(existing)}

    @app.post("/battles/{battle_id}/start")
    def start_battle(battle_id: int, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            if row["status"] != "CREWS_REGISTERED":
                raise HTTPException(409, f"cannot start from {row['status']}")
            now = app.state.clock()
            row["start_time"] = now.isoformat()
            row["end_time"] = (now + timedelta(seconds=row["risk_configuration"]["duration_seconds"])).isoformat()
            eng = build_engine(row)
            want = {"USDC": int(row["starting_capital"]), "WETH": 0}
            for cid, c in eng.crews.items():  # engine bookkeeping starts from `want`; the executor must really hold it
                have = c.runner.deps.executor.chain
                if any(have.get(k, 0) != v for k, v in want.items()):
                    raise HTTPException(409, f"crew {cid} executor holds {have}, battle expects {want}")
            eng.start()
            row["status"] = "ACTIVE"
            s.rpush(f"battle_events:{FEED}:{battle_id}", lifecycle(battle_id, "battle_started", "Battle started", now,
                                                            {"end_time": row["end_time"]}))
            save_engine(s, row, eng)
            s.set(f"battle:{battle_id}", row)
        return {"id": battle_id, "status": row["status"], "end_time": row["end_time"]}

    @app.post("/battles/{battle_id}/rounds")
    def run_round(battle_id: int, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            eng = open_engine(s, row)
            try:
                eng.run_round()
            except BattleError as exc:
                raise HTTPException(409, str(exc))
            save_engine(s, row, eng)
        return {"round": eng.round, "leaderboard": eng.leaderboard()}

    @app.post("/battles/{battle_id}/end")
    def end_battle(battle_id: int, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            eng = open_engine(s, row)
            try:
                close_window(s, row, eng)
            except BattleError as exc:
                raise HTTPException(409, str(exc))
        return {"id": battle_id, "status": row["status"]}

    @app.post("/battles/{battle_id}/finalize-chain")
    def finalize_chain(battle_id: int, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        """Creator retry for the on-chain close after settlement (never run from public reads, which hold no admin rights)."""
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            if row["status"] != "COMPLETED":
                raise HTTPException(409, "settle the battle first")
            chain_finalize(row)
            s.set(f"battle:{battle_id}", row)
        return {"id": battle_id, "chain_finalize": row.get("chain_finalize")}

    @app.post("/battles/{battle_id}/crews/{crew_id}/resync")
    def resync_crew(battle_id: int, crew_id: str, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        """Un-halt a crew whose books drifted from the chain: rebase them to the on-chain balances."""
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            eng = open_engine(s, row)
            try:
                eng.resync(crew_id)
            except BattleError as exc:
                raise HTTPException(409, str(exc))
            save_engine(s, row, eng)
        return {"id": battle_id, "crew_id": crew_id, "resynced": True}

    @app.post("/battles/{battle_id}/settle")
    def settle_battle(battle_id: int, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        with battle_lock(s, battle_id, wait=True):
            row = battle_or_404(s, battle_id)
            require_creator(row, user)
            eng = open_engine(s, row)
            try:
                return finish(s, row, eng, chain=True)
            except SettlementBlocked as exc:
                save_engine(s, row, eng)  # keep the HALTED state the failed reconciliation recorded
                raise HTTPException(409, f"settlement blocked: {exc}")
            except BattleError as exc:
                raise HTTPException(409, str(exc))

    def crew_detail(s: Store, crew_id: str) -> dict:
        c = s.get(f"crew:{crew_id}")
        cap = s.get(f"user:{c['captain_id']}")
        return {"id": c["id"], "name": c["crew_name"], "emblem": c["emblem"],
                "captain": {"id": cap["id"], "display_name": cap["display_name"], "ens_name": cap["ens_name"],
                            "wallet_address": cap["wallet_address"], "wallet_chain_type": cap.get("wallet_chain_type")}}

    def execution_mode() -> str:
        # The arena's MOCK banner and SIMULATED poster stay on until trades really go through the chain.
        return "onchain" if getattr(app.state.factory, "executor", None) else "mock"

    @app.get("/battles")
    def list_battles(s: Store = Depends(get_store)):
        out = []
        for bid in list(reversed(s.lrange("battles")))[:30]:
            r = s.get(f"battle:{bid}")
            out.append({"id": r["id"], "status": r["status"], "creator_id": r["creator_id"], "winner": r["winner_crew_id"],
                        "crew_details": [crew_detail(s, bc["crew_id"]) for bc in r["crews"]],
                        "starting_capital": r["starting_capital"], "duration_seconds": r["risk_configuration"]["duration_seconds"]})
        return out

    @app.get("/battles/{battle_id}")
    def get_battle(battle_id: int, s: Store = Depends(get_store)):
        row = battle_or_404(s, battle_id)
        advance(s, row)
        d = saved_engine(s, battle_id)
        return {"mode": execution_mode(), "creator_id": row["creator_id"],
                "round": d["engine"]["battle"]["round"] if d else 0,
                "crew_details": [crew_detail(s, bc["crew_id"]) for bc in row["crews"]],
                "server_time": app.state.clock().isoformat(), "round_interval_seconds": round_interval_seconds,
                "id": row["id"], "status": row["status"], "chain_id": row["chain_id"], "pool_id": row["pool_id"],
                "starting_capital": row["starting_capital"], "start_time": row["start_time"], "end_time": row["end_time"],
                "rules": row["risk_configuration"], "crews": [bc["crew_id"] for bc in row["crews"]],
                "winner": row["winner_crew_id"], "rounds_missed": row.get("rounds_missed", 0),
                "chain_finalize": row.get("chain_finalize"), "result_hash": row.get("result_hash")}

    def chain_meta() -> dict:
        e = os.environ
        return {"executors": json.loads(e.get("GRANDLINE_EXECUTORS", "{}")),
                "onchain_battles": json.loads(e.get("GRANDLINE_ONCHAIN_BATTLES", "{}")),
                "hook": e.get("GRANDLINE_HOOK_ADDRESS"), "pool_id": e.get("GRANDLINE_POOL_ID"),
                "rpc": e.get("GRANDLINE_RPC_URL"), "confirmations": int(e.get("GRANDLINE_CONFIRMATIONS", "3")),
                "explorer_tx": e.get("GRANDLINE_EXPLORER_TX_URL", "https://sepolia.basescan.org/tx/"),
                "tokens": [{"symbol": e.get(f"GRANDLINE_TOKEN{i}", d), "address": e.get(f"GRANDLINE_TOKEN{i}_ADDRESS"),
                            "decimals": int(e.get(f"GRANDLINE_DECIMALS{i}", dd))} for i, d, dd in ((0, "USDC", "6"), (1, "WETH", "18"))],
                "symbols": {a.lower(): sym for a, sym in ((e.get("GRANDLINE_TOKEN0_ADDRESS"), e.get("GRANDLINE_TOKEN0", "USDC")),
                                                         (e.get("GRANDLINE_TOKEN1_ADDRESS"), e.get("GRANDLINE_TOKEN1", "WETH"))) if a}}

    @app.get("/battles/{battle_id}/events")
    def battle_events(battle_id: int, after: int = 0, s: Store = Depends(get_store)):
        """Append-only feed. `after` is the count already seen, so a poller never gets an event twice."""
        row = battle_or_404(s, battle_id)
        advance(s, row)
        evs = s.lrange(f"battle_events:{FEED}:{battle_id}")
        # Redact on read too: covers events stored before redaction existed.
        return {"events": [scrub(e) for e in evs[after:]], "next": len(evs), "server_time": app.state.clock().isoformat()}

    def _fresh(rec: dict, now: datetime) -> bool:
        at = rec.get("checked_at")
        return bool(at) and (now - datetime.fromisoformat(at)).total_seconds() < TX_RECHECK_SECONDS

    @app.get("/battles/{battle_id}/transactions")
    def battle_transactions(battle_id: int, s: Store = Depends(get_store)):
        """Every execution attempt, rechecked against the chain on read until it is settled."""
        row = battle_or_404(s, battle_id)
        meta = chain_meta()
        onchain = execution_mode() == "onchain" and meta["rpc"]
        rpc = None
        if onchain:
            from grandline.onchain import Rpc
            rpc = Rpc(meta["rpc"])
        out, now = [], app.state.clock()
        for xid in s.lrange(f"battle_txids:{FEED}:{battle_id}"):
            key = f"battle_tx:{FEED}:{battle_id}:{xid}"
            rec = s.get(key)
            if rec is None:
                continue
            if not onchain:
                rec = {**rec, "state": "simulated", "settled": True}
            elif not rec.get("settled") and not _fresh(rec, now):
                try:
                    rec = refresh(rpc, rec, now, meta["confirmations"], 600, meta["symbols"])
                    s.set(key, rec)
                except Exception as exc:  # RPC down: say so; keep the last known state
                    rec = {**rec, "check_error": f"chain unreachable: {type(exc).__name__}"}
            out.append(scrub(rec))
        return {"chain_id": row["chain_id"], "mode": execution_mode(), "confirmations_required": meta["confirmations"],
                "explorer_tx": meta["explorer_tx"], "hook_address": meta["hook"], "pool_id": meta["pool_id"],
                "onchain_battle_id": meta["onchain_battles"].get(str(battle_id)), "tokens": meta["tokens"], "transactions": out}

    @app.get("/battles/{battle_id}/leaderboard")
    def leaderboard(battle_id: int, s: Store = Depends(get_store)):
        row = battle_or_404(s, battle_id)
        advance(s, row)
        return {"status": row["status"], "winner": row["winner_crew_id"], "ranking": leaderboard_rows(s, row),
                "result": row["result"], "result_hash": row.get("result_hash")}

    # ---------- ENS ----------
    def need_ens() -> EnsReader:
        if app.state.ens is None:
            raise HTTPException(503, "ENS reader not configured")
        return app.state.ens

    @app.post("/captains/me/ens")
    def link_ens(body: EnsClaim, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        """Link an ENS name to the caller. It must resolve (live) to the caller's wallet; claims are never trusted."""
        reader = need_ens()
        if user.get("wallet_chain_type") not in (None, "ethereum"):
            raise HTTPException(400, "ENS linking requires an Ethereum wallet")
        if not user["wallet_address"]:
            raise HTTPException(400, "no wallet linked to this account")
        try:
            user["ens_name"] = verify_captain(reader, body.name, user["wallet_address"])
        except InvalidName as exc:
            raise HTTPException(422, str(exc))
        s.set(f"user:{user['id']}", user)
        return {"ens_name": user["ens_name"], "wallet_address": user["wallet_address"]}

    @app.post("/captains/me/avatar")
    def set_avatar(body: AvatarChoice, s: Store = Depends(get_store), user: dict = Depends(current_user)):
        if body.avatar not in AVATARS:
            raise HTTPException(422, "unknown avatar")
        user["avatar"] = body.avatar
        s.set(f"user:{user['id']}", user)
        return {"avatar": user["avatar"]}

    @app.get("/ens/agents/{name}")
    def ens_agent(name: str):
        try:
            a = discover_agent(need_ens(), name)
        except InvalidName as exc:
            raise HTTPException(404, str(exc))
        return vars(a)

    @app.get("/ens/crews/{name}")
    def ens_crew(name: str):
        """Crew name -> captain and its three agent identities, all read live from ENS records."""
        try:
            d = discover_crew(need_ens(), name)
        except InvalidName:
            return {"registered": False}  # no records is a normal answer, not an error
        return {"registered": True, "crew": d["crew"], "captain": d["captain"], "payment_preference": d["payment_preference"], "agents": {r: vars(a) for r, a in d["agents"].items()}}

    # ---------- agent economy (Hedera) ----------
    @app.get("/crews/{crew_id}/economy")
    def crew_economy(crew_id: str, s: Store = Depends(get_store)):
        crew_or_404(s, crew_id)
        rows = s.lrange(f"crew_economy:{crew_id}")
        rev = sum(int(r["amount_tinybar"]) for r in rows if r["direction"] == "REVENUE")
        cost = sum(int(r["amount_tinybar"]) for r in rows if r["direction"] == "COST")
        return {"revenue_tinybar": str(rev), "cost_tinybar": str(cost), "net_tinybar": str(rev - cost),
                "entries": [{k: r[k] for k in ("agent", "direction", "counterparty", "input_type", "amount_tinybar", "tx",
                                               "hashscan_url", "purpose", "chain")} for r in rows]}

    @app.get("/me")
    def me(s: Store = Depends(get_store), user: dict = Depends(current_user)):
        crews = [s.get(f"crew:{cid}") for cid in s.lrange(f"captain_crews:{user['id']}")]
        return {"id": user["id"], "wallet_address": user["wallet_address"], "wallet_chain_type": user.get("wallet_chain_type"), "ens_name": user["ens_name"],
                "display_name": user["display_name"], "avatar": user.get("avatar"),
                "crews": [{"id": c["id"], "name": c["crew_name"], "emblem": c["emblem"]} for c in crews]}

    # ---------- captains ----------
    @app.get("/captains/{captain_id}")
    def captain(captain_id: str, s: Store = Depends(get_store)):
        uid = int(captain_id) if captain_id.isdigit() else s.get(f"user_by_wallet:{captain_id.lower()}")
        user = s.get(f"user:{uid}") if uid is not None else None
        if not user:
            raise HTTPException(404, "captain not found")
        crews = [s.get(f"crew:{cid}") for cid in s.lrange(f"captain_crews:{user['id']}")]
        ids = {c["id"] for c in crews}
        done = []
        for bid in {b for cid in ids for b in s.lrange(f"crew_battles:{cid}")}:
            b = s.get(f"battle:{bid}")
            if b["status"] == "COMPLETED" and ids & set((b["result"] or {}).get("crews", {})):
                done.append(b)
        best = max((b["result"]["crews"][c]["net_return_pct"] for b in done for c in b["result"]["crews"] if c in ids),
                   default=None)
        return {"id": user["id"], "wallet_address": user["wallet_address"], "wallet_chain_type": user.get("wallet_chain_type"), "ens_name": user["ens_name"],
                "display_name": user["display_name"], "avatar": user.get("avatar"),
                "crews": [{"id": c["id"], "crew_name": c["crew_name"]} for c in crews],
                "record": {"battles": len(done), "wins": sum(1 for b in done if b["winner_crew_id"] in ids),
                           "best_net_return_pct": best}}

    return app
