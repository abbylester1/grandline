"use client";
// Battle experience state. Everything here is derived from API events and chain-checked transactions; nothing
// is invented or advanced on a timer. Spec: ONCHAIN-ACTION-TRANSACTION-EXPERIENCE.md, BATTLE-EXPERIENCE-SPEC.md.
import { useEffect, useRef, useState } from "react";
import { api, type Battle, type BattleEvent, type EventPage, type TxRecord, type TxState } from "./api";

/** Cursor-polls the append-only feed. Events are keyed by event_id, so a retry or overlap never duplicates one. */
export function useEventFeed(battleId: string, ms = 2500) {
  const [events, setEvents] = useState<BattleEvent[]>([]);
  const [fresh, setFresh] = useState<Set<string>>(new Set()); // arrived in the latest poll: these may animate
  const [lastOk, setLastOk] = useState<Date | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cursor = useRef(0);
  const seen = useRef(new Set<string>());
  const first = useRef(true);
  useEffect(() => {
    cursor.current = 0; seen.current = new Set(); first.current = true; setEvents([]);
    let alive = true;
    const run = async () => {
      try {
        const page = await api<EventPage>(`/battles/${battleId}/events?after=${cursor.current}`);
        if (!alive) return;
        cursor.current = page.next;
        const add = page.events.filter((e) => !seen.current.has(e.event_id));
        add.forEach((e) => seen.current.add(e.event_id));
        if (add.length) setEvents((prev) => [...prev, ...add]);
        // History loaded on first open is shown still; only events that arrive while watching animate.
        setFresh(first.current ? new Set() : new Set(add.map((e) => e.event_id)));
        first.current = false;
        setLastOk(new Date()); setError(null);
      } catch (e) { if (alive) setError(e instanceof Error ? e.message : String(e)); }
    };
    void run();
    const t = setInterval(run, ms);
    return () => { alive = false; clearInterval(t); };
  }, [battleId, ms]);
  return { events, fresh, lastOk, error };
}

/** Battle phase from the API's authoritative status and times (spec §2). The API has no pause or cancel state. */
export type Phase = "LOBBY" | "COUNTDOWN" | "BATTLE_ACTIVE" | "BATTLE_SETTLING" | "BATTLE_COMPLETED";
export function phaseOf(b: Battle): Phase {
  if (b.status === "COMPLETED") return "BATTLE_COMPLETED";
  if (b.status === "SETTLING") return "BATTLE_SETTLING";
  if (b.status === "ACTIVE") {
    // Trading window over but nobody has called End yet: rounds no longer run, so say settling.
    if (b.end_time && new Date(b.server_time) >= new Date(b.end_time)) return "BATTLE_SETTLING";
    return "BATTLE_ACTIVE";
  }
  return "LOBBY";
}

/** The one state every arena banner, badge and control reads. Times use the API's server_time, never the browser clock. */
export type ArenaKey = "waiting" | "ready" | "live" | "window_over" | "settling" | "complete";
export type ArenaState = { key: ArenaKey; label: string; title: string; detail: string; tone: "neutral" | "live" | "warn" | "done" };

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

export function arenaState(b: Battle, o: { haltedNames?: string[]; winnerName?: string | null } = {}): ArenaState {
  const halted = o.haltedNames ?? [];
  const haltNote = halted.length ? ` ${halted.join(" and ")} halted earlier and will be scored from on-chain balances.` : "";
  const left = b.end_time ? Math.max(0, Math.floor((new Date(b.end_time).getTime() - new Date(b.server_time).getTime()) / 1000)) : b.rules.duration_seconds;
  switch (b.status) {
    case "CREATED": {
      const n = b.crew_details.length;
      return { key: "waiting", label: "Waiting", tone: "neutral", title: "Waiting for crews",
        detail: n < 2 ? `${2 - n} more crew${2 - n > 1 ? "s" : ""} needed. Join from the lobby.` : "Both crews are in." };
    }
    case "CREWS_REGISTERED":
      return { key: "ready", label: "Ready", tone: "neutral", title: "Ready to start", detail: "Both crews are in. Waiting for the creator to start." };
    case "ACTIVE":
      if (left > 0) return { key: "live", label: "Live", tone: "live", title: `Live · round ${b.round}`, detail: `Ends in ${mmss(left)}.${haltNote}` };
      return { key: "window_over", label: "Ended", tone: "warn", title: "Trading window ended",
        detail: `No more rounds can run. Waiting for the creator to end and settle the battle.${haltNote}` };
    case "SETTLING":
      return { key: "settling", label: "Settling", tone: "warn", title: "Final check running", detail: `Waiting for the creator to settle.${haltNote}` };
    default:
      return { key: "complete", label: "Complete", tone: "done", title: o.winnerName ? `Winner: ${o.winnerName}` : "Battle complete: a tie",
        detail: o.winnerName ? "Best net return wins. A tie goes to the smaller dip." : "Equal returns and equal dips, so no winner." };
  }
}

/** What a crew's latest action is doing right now, joining its events with its transaction's checked state. */
export type Stage =
  | "idle" | "signal" | "holding" | "proposed" | "approved" | "rejected" | "failed_presubmit"
  | "submitted" | "pending" | "included" | "confirmed" | "reverted" | "dropped" | "reorged" | "simulated" | "reconciled" | "halted";

export function txStage(t: TxRecord | undefined): Stage | null {
  if (!t) return null;
  const m: Record<TxState, Stage> = { prepared: "failed_presubmit", submitted: "submitted", pending: "pending", included: "included",
    confirmed: "confirmed", reverted: "reverted", dropped: "dropped", reorged: "reorged", simulated: "simulated" };
  return m[t.state];
}

export type ActionView = { actionId: string; crewId: string; round: number | null; events: BattleEvent[]; tx?: TxRecord; stage: Stage };

export function groupActions(events: BattleEvent[], txs: TxRecord[]): ActionView[] {
  const txBy = new Map(txs.map((t) => [t.action_id, t]));
  const by = new Map<string, BattleEvent[]>();
  for (const e of events) if (e.crew_id) by.set(e.action_id, [...(by.get(e.action_id) ?? []), e]);
  return [...by.entries()].map(([actionId, evs]) => {
    const tx = txBy.get(actionId);
    return { actionId, crewId: evs[0].crew_id!, round: evs[0].round, events: evs, tx, stage: stageOf(evs, tx) };
  });
}

function stageOf(evs: BattleEvent[], tx?: TxRecord): Stage {
  const has = (t: string) => evs.some((e) => e.type === t);
  if (has("crew_halted")) return "halted";
  const ts = txStage(tx);
  // Reconciled only counts once the chain also says confirmed; a reorg takes it back.
  if (ts === "confirmed" && has("portfolio_reconciled")) return "reconciled";
  if (ts) return ts;
  if (has("transaction_submitted")) return "submitted";
  if (has("execution_failed")) return "failed_presubmit";
  if (has("trade_rejected")) return "rejected";
  if (has("trade_approved")) return "approved";
  if (has("trade_proposed")) return "proposed";
  if (has("no_trade")) return "holding";
  if (has("signal_detected")) return "signal";
  return "idle";
}

/** Labels and the agent in focus (spec §5 table). `tone` drives colour only; text always states the status. */
export const STAGE: Record<Stage, { label: string; agent: "navigator" | "trader" | "riskmaster" | "executor" | null; tone: "neutral" | "pending" | "good" | "bad" }> = {
  idle: { label: "Waiting", agent: null, tone: "neutral" },
  signal: { label: "Signal identified", agent: "navigator", tone: "neutral" },
  holding: { label: "Holding: no trade", agent: "navigator", tone: "neutral" },
  proposed: { label: "Move proposed", agent: "trader", tone: "pending" },
  approved: { label: "Approved for execution", agent: "riskmaster", tone: "pending" },
  rejected: { label: "Rejected", agent: "riskmaster", tone: "bad" },
  failed_presubmit: { label: "Failed before submission", agent: "executor", tone: "bad" },
  submitted: { label: "Transaction submitted", agent: "executor", tone: "pending" },
  pending: { label: "Pending in mempool", agent: "executor", tone: "pending" },
  included: { label: "Included in block", agent: "executor", tone: "pending" },
  confirmed: { label: "Confirmed", agent: "executor", tone: "good" },
  reverted: { label: "Transaction reverted", agent: "executor", tone: "bad" },
  dropped: { label: "Dropped or replaced", agent: "executor", tone: "bad" },
  reorged: { label: "Reorged: waiting again", agent: "executor", tone: "pending" },
  simulated: { label: "Simulated fill (mock)", agent: "executor", tone: "neutral" },
  reconciled: { label: "Portfolio updated", agent: null, tone: "good" },
  halted: { label: "Halted: fail closed", agent: null, tone: "bad" },
};

export const EVENT_LABEL: Record<string, string> = {
  signal_detected: "Signal identified", no_trade: "No trade", agent_error: "Agent error", trade_proposed: "Move proposed",
  trade_approved: "Approved", trade_rejected: "Rejected", execution_failed: "Failed before submission",
  transaction_submitted: "Transaction submitted", portfolio_reconciled: "Portfolio reconciled", crew_halted: "Crew halted",
  battle_started: "Battle started", battle_settling: "Trading closed", battle_completed: "Battle completed",
};
export const EVIDENCE_LABEL = { offchain_agent: "Agent (off-chain)", application: "Application", onchain: "On-chain" } as const;

export function prefersReducedMotion() {
  return typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}
