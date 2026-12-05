"""PRD section 14 data model. Token amounts are stored as decimal strings (18-decimal values overflow int64)."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    privy_did: Mapped[str] = mapped_column(String, unique=True)
    wallet_address: Mapped[str | None] = mapped_column(String, unique=True, nullable=True)
    ens_name: Mapped[str | None] = mapped_column(String, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String, nullable=True)
    profile_image: Mapped[str | None] = mapped_column(String, nullable=True)


class Crew(Base):
    __tablename__ = "crews"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    captain_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    crew_name: Mapped[str] = mapped_column(String)
    emblem: Mapped[str | None] = mapped_column(String, nullable=True)
    agent_configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    agents: Mapped[list["Agent"]] = relationship(back_populates="crew", cascade="all, delete-orphan")


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(primary_key=True)
    crew_id: Mapped[str] = mapped_column(ForeignKey("crews.id"))
    agent_role: Mapped[str] = mapped_column(String)  # navigator | trader | riskmaster
    status: Mapped[str] = mapped_column(String, default="IDLE")
    configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    hedera_account_id: Mapped[str | None] = mapped_column(String, nullable=True)
    crew: Mapped[Crew] = relationship(back_populates="agents")


class BattleRow(Base):
    __tablename__ = "battles"
    id: Mapped[int] = mapped_column(primary_key=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String, default="CREATED")
    chain_id: Mapped[int] = mapped_column(Integer)
    pool_id: Mapped[str] = mapped_column(String)
    starting_capital: Mapped[str] = mapped_column(String)
    start_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    end_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_configuration: Mapped[dict] = mapped_column(JSON)
    winner_crew_id: Mapped[str | None] = mapped_column(String, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)


class BattleCrew(Base):
    __tablename__ = "battle_crews"
    __table_args__ = (UniqueConstraint("battle_id", "crew_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    battle_id: Mapped[int] = mapped_column(ForeignKey("battles.id"))
    crew_id: Mapped[str] = mapped_column(ForeignKey("crews.id"))
    executor_address: Mapped[str | None] = mapped_column(String, nullable=True)
    starting_balance: Mapped[str] = mapped_column(String)
    final_balance: Mapped[str | None] = mapped_column(String, nullable=True)


class TradeProposalRow(Base):
    __tablename__ = "trade_proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    battle_id: Mapped[int] = mapped_column(ForeignKey("battles.id"))
    crew_id: Mapped[str] = mapped_column(String)
    round: Mapped[int] = mapped_column(Integer)
    navigator_signal: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    trade_proposal: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    risk_decision: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(String, nullable=True)


class TradeRow(Base):
    __tablename__ = "trades"
    id: Mapped[int] = mapped_column(primary_key=True)
    transaction_hash: Mapped[str] = mapped_column(String, index=True)
    battle_id: Mapped[int] = mapped_column(ForeignKey("battles.id"))
    crew_id: Mapped[str] = mapped_column(String)
    round: Mapped[int] = mapped_column(Integer)
    token_in: Mapped[str] = mapped_column(String)
    token_out: Mapped[str] = mapped_column(String)
    amount_in: Mapped[str] = mapped_column(String)
    amount_out: Mapped[str] = mapped_column(String)
    gas_cost: Mapped[str] = mapped_column(String, default="0")
    status: Mapped[str] = mapped_column(String, default="CONFIRMED")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    battle_id: Mapped[int] = mapped_column(ForeignKey("battles.id"))
    crew_id: Mapped[str] = mapped_column(String)
    round: Mapped[int] = mapped_column(Integer)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    nav: Mapped[float] = mapped_column(Float)
    net_return: Mapped[float] = mapped_column(Float)
    drawdown_bps: Mapped[int] = mapped_column(Integer)


class AgentEconomy(Base):
    """Hedera revenue/cost ledger rows (one per verified transaction)."""
    __tablename__ = "agent_economy"
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    direction: Mapped[str] = mapped_column(String)  # REVENUE | COST
    provider: Mapped[str] = mapped_column(String)  # counterparty account
    input_type: Mapped[str] = mapped_column(String)
    amount_paid: Mapped[str] = mapped_column(String)  # tinybars
    transaction_hash: Mapped[str] = mapped_column(String, unique=True)
    chain_id: Mapped[str] = mapped_column(String)  # e.g. hedera-testnet
    purpose: Mapped[str] = mapped_column(String, default="")
    hashscan_url: Mapped[str] = mapped_column(String, default="")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
