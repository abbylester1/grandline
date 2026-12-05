from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import threading

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from grandline.battle import Battle, BattleError, SettlementBlocked
from grandline.graph import UNIT
from grandline.schemas import BattleRules, BattleStatus

from .auth import TokenVerifier, current_user, get_db
from .engine import EngineFactory, MockEngineFactory
from grandline_ens.names import InvalidName
from grandline_ens.reader import EnsReader, discover_agent, verify_captain

from .models import (Agent, AgentEconomy, BattleCrew, BattleRow, Base, Crew, PortfolioSnapshot, TradeProposalRow, TradeRow, User)

ROLES = ("navigator", "trader", "riskmaster")


class CrewCreate(BaseModel):
    crew_name: str = Field(min_length=1, max_length=60)
    emblem: str | None = None


class BattleCreate(BaseModel):
    chain_id: int = 84532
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


class RegisterCrew(BaseModel):
    crew_id: str


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_app(verifier: TokenVerifier, database_url: str = "sqlite://", factory: EngineFactory | None = None,
               ens: EnsReader | None = None, clock: Callable[[], datetime] = utcnow,
               cors_origins: list[str] | None = None) -> FastAPI:
    app = FastAPI(title="GRANDLINE API")
    if cors_origins:
        app.add_middleware(CORSMiddleware, allow_origins=cors_origins, allow_methods=["*"], allow_headers=["*"])
    kw = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool} if database_url.startswith("sqlite") else {}
    engine_db = create_engine(database_url, **kw)
    Base.metadata.create_all(engine_db)
    app.state.session_factory = sessionmaker(engine_db, expire_on_commit=False)
    app.state.db_lock = threading.Lock() if database_url.startswith("sqlite") else None
    app.state.verifier = verifier
    app.state.factory = factory or MockEngineFactory()
    app.state.clock = clock
    app.state.ens = ens
    app.state.engines: dict[int, Battle] = {}      # live engines (in-memory; see README limitation)
    app.state.persisted: dict[tuple[int, str], dict] = {}

    # ---------- helpers ----------
    def battle_or_404(db: Session, battle_id: int) -> BattleRow:
        row = db.get(BattleRow, battle_id)
        if not row:
            raise HTTPException(404, "battle not found")
        return row

    def require_creator(row: BattleRow, user: User) -> None:
        if row.creator_id != user.id:
            raise HTTPException(403, "only the battle creator can do this")

    def engine_for(battle_id: int) -> Battle:
        eng = app.state.engines.get(battle_id)
        if eng is None:
            raise HTTPException(409, "battle engine not running")
        return eng

    def persist(db: Session, row: BattleRow, eng: Battle) -> None:
        for cid, c in eng.crews.items():
            mark = app.state.persisted.setdefault((row.id, cid), {"events": 0, "snaps": 0})
            for s in c.snapshots[mark["snaps"]:]:
                db.add(PortfolioSnapshot(battle_id=row.id, crew_id=cid, round=s["round"],
                                         timestamp=datetime.fromisoformat(s["timestamp"]), nav=s["nav"],
                                         net_return=s["net_return_pct"], drawdown_bps=s["drawdown_bps"]))
            mark["snaps"] = len(c.snapshots)
            events = c.runner.state().get("events", [])
            new = events[mark["events"]:]
            mark["events"] = len(events)
            by_round: dict[int, dict] = {}
            for e in new:
                r = by_round.setdefault(e["round"], {})
                r[e["type"]] = e
            for rnd, ev in by_round.items():
                if "PROPOSAL" in ev:
                    decision = ev.get("APPROVED") or ev.get("REJECTED") or {}
                    sig = ev.get("SIGNAL")
                    prop = {k: v for k, v in ev["PROPOSAL"].items() if k not in ("round", "crew_id", "type")}
                    db.add(TradeProposalRow(
                        battle_id=row.id, crew_id=cid, round=rnd, navigator_signal=sig, trade_proposal=prop,
                        risk_decision={"decision": "APPROVE" if "APPROVED" in ev else "REJECT", "reason": decision.get("reason")},
                        rejection_reason=ev["REJECTED"]["reason"] if "REJECTED" in ev else None))
                if "TRADE_CONFIRMED" in ev:
                    t = ev["TRADE_CONFIRMED"]
                    db.add(TradeRow(transaction_hash=t["tx_hash"], battle_id=row.id, crew_id=cid, round=rnd,
                                    token_in=t["token_in"], token_out=t["token_out"], amount_in=t["amount_in"],
                                    amount_out=t["amount_out"], gas_cost=t["gas_cost"], timestamp=app.state.clock()))
        db.commit()

    def board(db: Session, row: BattleRow) -> list[dict]:
        eng = app.state.engines.get(row.id)
        if eng and eng.crews:
            return eng.leaderboard()
        snaps = db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.battle_id == row.id)
                           .order_by(PortfolioSnapshot.round)).all()
        last: dict[str, PortfolioSnapshot] = {s.crew_id: s for s in snaps}
        return sorted(({"crew_id": k, "nav": v.nav, "net_return_pct": v.net_return, "max_drawdown_bps": 0}
                       for k, v in last.items()), key=lambda r: -r["net_return_pct"])

    # ---------- crews ----------
    @app.post("/crews", status_code=201)
    def create_crew(body: CrewCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
        import uuid
        crew = Crew(id=uuid.uuid4().hex, captain_id=user.id, crew_name=body.crew_name, emblem=body.emblem,
                    agent_configuration={"preset": "default"})
        crew.agents = [Agent(agent_role=r, status="IDLE", configuration={"preset": "default"}) for r in ROLES]
        db.add(crew)
        db.commit()
        return {"id": crew.id, "crew_name": crew.crew_name, "captain_id": user.id, "agents": list(ROLES)}

    @app.get("/crews/{crew_id}/agents")
    def crew_agents(crew_id: str, db: Session = Depends(get_db)):
        crew = db.get(Crew, crew_id)
        if not crew:
            raise HTTPException(404, "crew not found")
        latest: dict[str, dict] = {}
        for bid, eng in app.state.engines.items():
            if crew_id in eng.crews:
                st = eng.crews[crew_id].runner.state()
                evs = st.get("events", [])
                kinds = {"navigator": ("SIGNAL", "AGENT_ERROR"), "trader": ("PROPOSAL", "NO_TRADE"),
                         "riskmaster": ("APPROVED", "REJECTED", "BLOCKED_AT_EXECUTOR")}
                for role, ks in kinds.items():
                    hit = [e for e in evs if e["type"] in ks]
                    latest[role] = {"last_event": hit[-1] if hit else None, "halted": bool(st.get("halted"))}
        return [{"role": a.agent_role, "status": "HALTED" if latest.get(a.agent_role, {}).get("halted") else a.status,
                 "last_event": latest.get(a.agent_role, {}).get("last_event"), "hedera_account_id": a.hedera_account_id}
                for a in crew.agents]

    @app.get("/crews/{crew_id}/trades")
    def crew_trades(crew_id: str, db: Session = Depends(get_db)):
        rows = db.scalars(select(TradeRow).where(TradeRow.crew_id == crew_id).order_by(TradeRow.id)).all()
        props = db.scalars(select(TradeProposalRow).where(TradeProposalRow.crew_id == crew_id).order_by(TradeProposalRow.id)).all()
        return {"trades": [{"tx_hash": t.transaction_hash, "battle_id": t.battle_id, "round": t.round, "token_in": t.token_in,
                            "token_out": t.token_out, "amount_in": t.amount_in, "amount_out": t.amount_out,
                            "gas_cost": t.gas_cost, "status": t.status} for t in rows],
                "proposals": [{"battle_id": p.battle_id, "round": p.round, "signal": p.navigator_signal,
                               "proposal": p.trade_proposal, "decision": p.risk_decision,
                               "rejection_reason": p.rejection_reason} for p in props]}

    @app.get("/crews/{crew_id}/portfolio")
    def crew_portfolio(crew_id: str, db: Session = Depends(get_db)):
        for eng in app.state.engines.values():
            if crew_id in eng.crews:
                st = eng.crews[crew_id].runner.state()
                p = st["portfolio"]
                return {"crew_id": crew_id, "balances": p["balances"], "nav": p["nav"], "start_nav": p["start_nav"],
                        "net_return_pct": (p["nav"] - p["start_nav"]) / p["start_nav"] * 100, "halted": bool(st.get("halted")),
                        "snapshots": eng.snapshots(crew_id)}
        snaps = db.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.crew_id == crew_id)
                           .order_by(PortfolioSnapshot.id)).all()
        if not snaps:
            raise HTTPException(404, "no portfolio for crew")
        return {"crew_id": crew_id, "nav": snaps[-1].nav, "net_return_pct": snaps[-1].net_return,
                "snapshots": [{"round": s.round, "nav": s.nav, "net_return_pct": s.net_return} for s in snaps]}

    # ---------- battles ----------
    @app.post("/battles", status_code=201)
    def create_battle(body: BattleCreate, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = BattleRow(creator_id=user.id, status="CREATED", chain_id=body.chain_id, pool_id=body.pool_id,
                        starting_capital=str(body.starting_capital_usdc * UNIT), risk_configuration=body.model_dump())
        db.add(row)
        db.commit()
        return {"id": row.id, "status": row.status}

    @app.post("/battles/{battle_id}/crews")
    def register_crew(battle_id: int, body: RegisterCrew, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = battle_or_404(db, battle_id)
        crew = db.get(Crew, body.crew_id)
        if not crew:
            raise HTTPException(404, "crew not found")
        if crew.captain_id != user.id:
            raise HTTPException(403, "you are not this crew's captain")
        if row.status != "CREATED":
            raise HTTPException(409, f"battle is {row.status}")
        existing = db.scalars(select(BattleCrew).where(BattleCrew.battle_id == row.id).order_by(BattleCrew.id)).all()
        if any(bc.crew_id == crew.id for bc in existing):
            raise HTTPException(409, "crew already registered")
        if any(db.get(Crew, bc.crew_id).captain_id == user.id for bc in existing):
            raise HTTPException(409, "a captain cannot enter both sides of a battle")
        db.add(BattleCrew(battle_id=row.id, crew_id=crew.id, starting_balance=row.starting_capital))
        if len(existing) + 1 == 2:
            row.status = "CREWS_REGISTERED"
        db.commit()
        return {"battle_id": row.id, "status": row.status, "crews": len(existing) + 1}

    @app.post("/battles/{battle_id}/start")
    def start_battle(battle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = battle_or_404(db, battle_id)
        require_creator(row, user)
        if row.status != "CREWS_REGISTERED":
            raise HTTPException(409, f"cannot start from {row.status}")
        cfg = row.risk_configuration
        now = app.state.clock()
        rules = BattleRules(
            battle_id=row.id, status=BattleStatus.ACTIVE, start_time=now, end_time=now + timedelta(seconds=cfg["duration_seconds"]),
            allowed_tokens=frozenset(cfg["allowed_tokens"]), pool_id=row.pool_id, max_trade_amount=cfg["max_trade_usdc"] * UNIT,
            max_slippage_bps=cfg["max_slippage_bps"], max_drawdown_bps=cfg["max_drawdown_bps"],
            max_daily_loss_bps=cfg["max_daily_loss_bps"], quote_ttl_seconds=cfg["quote_ttl_seconds"])
        crew_ids = [bc.crew_id for bc in db.scalars(select(BattleCrew).where(BattleCrew.battle_id == row.id).order_by(BattleCrew.id)).all()]
        starting = {"USDC": int(row.starting_capital), "WETH": 0}
        eng = app.state.factory.build(rules, crew_ids, starting, app.state.clock)
        eng.start()
        app.state.engines[row.id] = eng
        row.status, row.start_time, row.end_time = "ACTIVE", rules.start_time, rules.end_time
        persist(db, row, eng)
        return {"id": row.id, "status": row.status, "end_time": rules.end_time.isoformat()}

    @app.post("/battles/{battle_id}/rounds")
    def run_round(battle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = battle_or_404(db, battle_id)
        require_creator(row, user)
        eng = engine_for(battle_id)
        try:
            eng.run_round()
        except BattleError as exc:
            raise HTTPException(409, str(exc))
        persist(db, row, eng)
        return {"round": eng.round, "leaderboard": eng.leaderboard()}

    @app.post("/battles/{battle_id}/end")
    def end_battle(battle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = battle_or_404(db, battle_id)
        require_creator(row, user)
        try:
            engine_for(battle_id).end()
        except BattleError as exc:
            raise HTTPException(409, str(exc))
        row.status = "SETTLING"
        db.commit()
        return {"id": row.id, "status": row.status}

    @app.post("/battles/{battle_id}/settle")
    def settle_battle(battle_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
        row = battle_or_404(db, battle_id)
        require_creator(row, user)
        eng = engine_for(battle_id)
        try:
            res = eng.settle()
        except SettlementBlocked as exc:
            raise HTTPException(409, f"settlement blocked: {exc}")
        except BattleError as exc:
            raise HTTPException(409, str(exc))
        persist(db, row, eng)
        row.status, row.winner_crew_id = "COMPLETED", res.winner
        row.result = {"winner": res.winner, "valuation_prices": res.valuation_prices, "valuation_time": res.valuation_time.isoformat(),
                      "crews": {k: {**vars(v), "final_balances": {t: str(b) for t, b in v.final_balances.items()}} for k, v in res.crews.items()}}
        for bc in db.scalars(select(BattleCrew).where(BattleCrew.battle_id == row.id)).all():
            bc.final_balance = str(res.crews[bc.crew_id].final_balances.get("USDC", 0))
        db.commit()
        return row.result

    def crew_detail(db: Session, crew_id: str) -> dict:
        c = db.get(Crew, crew_id)
        cap = db.get(User, c.captain_id)
        return {"id": c.id, "name": c.crew_name, "emblem": c.emblem,
                "captain": {"id": cap.id, "display_name": cap.display_name, "ens_name": cap.ens_name,
                            "wallet_address": cap.wallet_address}}

    def execution_mode() -> str:
        return "mock" if type(app.state.factory).__name__.endswith(("MockEngineFactory", "DemoFactory")) or \
            isinstance(app.state.factory, MockEngineFactory) else "onchain"

    @app.get("/battles")
    def list_battles(db: Session = Depends(get_db)):
        rows = db.scalars(select(BattleRow).order_by(BattleRow.id.desc()).limit(30)).all()
        out = []
        for r in rows:
            ids = [bc.crew_id for bc in db.scalars(select(BattleCrew).where(BattleCrew.battle_id == r.id).order_by(BattleCrew.id)).all()]
            out.append({"id": r.id, "status": r.status, "creator_id": r.creator_id, "winner": r.winner_crew_id,
                        "crew_details": [crew_detail(db, i) for i in ids], "starting_capital": r.starting_capital,
                        "duration_seconds": r.risk_configuration["duration_seconds"]})
        return out

    @app.get("/battles/{battle_id}")
    def get_battle(battle_id: int, db: Session = Depends(get_db)):
        row = battle_or_404(db, battle_id)
        crews = db.scalars(select(BattleCrew).where(BattleCrew.battle_id == row.id).order_by(BattleCrew.id)).all()
        return {"mode": execution_mode(), "creator_id": row.creator_id, "round": getattr(app.state.engines.get(row.id), "round", 0),
                "crew_details": [crew_detail(db, bc.crew_id) for bc in crews], "server_time": app.state.clock().isoformat(),
                "id": row.id, "status": row.status, "chain_id": row.chain_id, "pool_id": row.pool_id,
                "starting_capital": row.starting_capital, "start_time": row.start_time, "end_time": row.end_time,
                "rules": row.risk_configuration, "crews": [bc.crew_id for bc in crews], "winner": row.winner_crew_id}

    @app.get("/battles/{battle_id}/leaderboard")
    def leaderboard(battle_id: int, db: Session = Depends(get_db)):
        row = battle_or_404(db, battle_id)
        return {"status": row.status, "winner": row.winner_crew_id, "ranking": board(db, row), "result": row.result}

    # ---------- ENS ----------
    def need_ens() -> EnsReader:
        if app.state.ens is None:
            raise HTTPException(503, "ENS reader not configured")
        return app.state.ens

    @app.post("/captains/me/ens")
    def link_ens(body: EnsClaim, db: Session = Depends(get_db), user: User = Depends(current_user)):
        """Link an ENS name to the caller. It must resolve (live) to the caller's wallet; claims are never trusted."""
        reader = need_ens()
        if not user.wallet_address:
            raise HTTPException(400, "no wallet linked to this account")
        try:
            user.ens_name = verify_captain(reader, body.name, user.wallet_address)
        except InvalidName as exc:
            raise HTTPException(422, str(exc))
        db.commit()
        return {"ens_name": user.ens_name, "wallet_address": user.wallet_address}

    @app.get("/ens/agents/{name}")
    def ens_agent(name: str):
        try:
            a = discover_agent(need_ens(), name)
        except InvalidName as exc:
            raise HTTPException(404, str(exc))
        return vars(a)

    # ---------- agent economy (Hedera) ----------
    @app.get("/crews/{crew_id}/economy")
    def crew_economy(crew_id: str, db: Session = Depends(get_db)):
        crew = db.get(Crew, crew_id)
        if not crew:
            raise HTTPException(404, "crew not found")
        ids = {a.id: a.agent_role for a in crew.agents}
        rows = db.scalars(select(AgentEconomy).where(AgentEconomy.agent_id.in_(ids)).order_by(AgentEconomy.id)).all()
        rev = sum(int(r.amount_paid) for r in rows if r.direction == "REVENUE")
        cost = sum(int(r.amount_paid) for r in rows if r.direction == "COST")
        return {"revenue_tinybar": str(rev), "cost_tinybar": str(cost), "net_tinybar": str(rev - cost),
                "entries": [{"agent": ids[r.agent_id], "direction": r.direction, "counterparty": r.provider,
                             "input_type": r.input_type, "amount_tinybar": r.amount_paid, "tx": r.transaction_hash,
                             "hashscan_url": r.hashscan_url, "purpose": r.purpose, "chain": r.chain_id} for r in rows]}

    @app.get("/me")
    def me(db: Session = Depends(get_db), user: User = Depends(current_user)):
        crews = db.scalars(select(Crew).where(Crew.captain_id == user.id)).all()
        return {"id": user.id, "wallet_address": user.wallet_address, "ens_name": user.ens_name,
                "display_name": user.display_name, "crews": [{"id": c.id, "name": c.crew_name, "emblem": c.emblem} for c in crews]}

    # ---------- captains ----------
    @app.get("/captains/{captain_id}")
    def captain(captain_id: str, db: Session = Depends(get_db)):
        user = db.get(User, int(captain_id)) if captain_id.isdigit() else db.scalar(select(User).where(User.wallet_address == captain_id.lower()))
        if not user:
            raise HTTPException(404, "captain not found")
        crews = db.scalars(select(Crew).where(Crew.captain_id == user.id)).all()
        ids = {c.id for c in crews}
        done = [b for b in db.scalars(select(BattleRow).where(BattleRow.status == "COMPLETED")).all()
                if ids & set((b.result or {}).get("crews", {}))]
        best = max((b.result["crews"][c]["net_return_pct"] for b in done for c in b.result["crews"] if c in ids), default=None)
        return {"id": user.id, "wallet_address": user.wallet_address, "ens_name": user.ens_name, "display_name": user.display_name,
                "crews": [{"id": c.id, "crew_name": c.crew_name} for c in crews],
                "record": {"battles": len(done), "wins": sum(1 for b in done if b.winner_crew_id in ids), "best_net_return_pct": best}}

    return app
