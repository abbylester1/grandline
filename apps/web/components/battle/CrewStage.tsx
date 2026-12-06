"use client";
import { Character, CrewEmblem, Emblem, FACTION, type Role, type Side } from "../Brand";
import { fmtPct, fmtUsd, type CrewDetail, type Portfolio } from "@/lib/api";
import { STAGE, type ActionView } from "@/lib/battle";
import { useEffect } from "react";
import { play, type Sfx } from "@/lib/sfx";
import { StatusBadge } from "./shared";

// Decorative onomatopoeia for events that just arrived; status text carries the meaning.
const SFX: Record<string, string> = { good: "DON!", bad: "NO!", pending: "SWOOSH" };
const SOUND: Record<string, Sfx> = { good: "don", bad: "no", pending: "swoosh" };

const FLOW: { key: "navigator" | "trader" | "riskmaster" | "executor"; label: string }[] = [
  { key: "navigator", label: "Navigator" }, { key: "trader", label: "Trader" }, { key: "riskmaster", label: "Riskmaster" }, { key: "executor", label: "Executor" }];

/** Per step: what the latest action shows for that agent (from its events, not from time). */
function flowStatus(a: ActionView | undefined): Record<string, string> {
  const out: Record<string, string> = { navigator: "Waiting", trader: "Waiting", riskmaster: "Waiting", executor: "Waiting" };
  if (!a) return out;
  const has = (t: string) => a.events.find((e) => e.type === t);
  const sig = has("signal_detected");
  if (sig) out.navigator = String((sig.payload.signal as string) ?? "Signal");
  if (has("no_trade")) { out.trader = "No trade"; return out; }
  if (has("trade_proposed")) out.trader = "Proposed";
  if (has("trade_approved")) out.riskmaster = "Approved";
  if (has("trade_rejected")) out.riskmaster = "Rejected";
  if (a.tx || has("transaction_submitted") || has("execution_failed")) out.executor = STAGE[a.stage].label;
  return out;
}

export function AgentFlow({ action, side }: { action?: ActionView; side: Side }) {
  const st = flowStatus(action);
  const focus = action ? STAGE[action.stage].agent : null;
  return (
    <ol className="gl-flow" aria-label={`Agent workflow, Crew ${side}`}>
      {FLOW.map((f) => (
        <li key={f.key} className="gl-flow__step gl-agent-focus" data-active={focus === f.key}>
          {f.key !== "executor"
            ? <Character role={f.key as Role} side={side} className="gl-flow__art" />
            : <Emblem decorative className="gl-flow__art gl-flow__exec" />}
          <span className="gl-flow__name">{f.label}</span>
          <span className="gl-flow__status num">{st[f.key]}</span>
        </li>))}
    </ol>
  );
}

export function CrewStage({ crew, side, portfolio, action, fresh, onInspect, startNav }: {
  crew: CrewDetail; side: Side; portfolio: Portfolio | null; action?: ActionView; fresh: boolean;
  onInspect: (a: ActionView) => void; startNav?: number;
}) {
  const ret = portfolio?.net_return_pct;
  const last = portfolio?.snapshots.at(-1);
  const stage = action?.stage ?? "idle";
  const motion = !fresh ? "" : STAGE[stage].tone === "good" ? "gl-event-confirmed" : STAGE[stage].tone === "bad" ? "gl-event-rejected" : "gl-battle-panel-enter";
  const latest = action?.events.at(-1);
  const tone = STAGE[stage].tone;
  // Sound only for a fresh event, once per event (sounds stay off unless the user enables them).
  useEffect(() => { if (fresh && SOUND[tone]) play(SOUND[tone]); }, [fresh, latest?.event_id, tone]);
  return (
    <section className={`gl-crew-zone gl-crew-zone--${side.toLowerCase()}`} aria-label={`Crew ${side}: ${crew.name}`}>
      <header className="gl-crew-zone__head">
        <CrewEmblem side={side} label={crew.name} className="h-14 w-14 shrink-0" />
        <div className="min-w-0">
          <div className="gl-crew-zone__faction">{FACTION[side]} · Crew {side}</div>
          <h2 className="headline truncate text-3xl">{crew.name}</h2>
        </div>
      </header>
      <div className="gl-nav-box" aria-live="polite">
        <div className="text-xs uppercase tracking-wider text-line">Portfolio value · checked on-chain</div>
        <div key={portfolio?.nav ?? "none"} className="num gl-tick text-3xl">{fmtUsd(portfolio?.nav)}</div>
        <div className={`num ${ret == null ? "" : ret >= 0 ? "text-up-dark" : "text-down-dark"}`}>{fmtPct(ret)} net return
          {startNav != null && <span className="text-xs text-line"> · from {fmtUsd(startNav)}</span>}</div>
        <div className="num text-xs text-line">{last ? `valued ${new Date(last.timestamp).toLocaleTimeString()} · round ${last.round}` : "not valued yet"}</div>
        {portfolio?.halted && <div className="gl-halt" role="status">This crew stopped trading: its books did not match the chain. That is the safety check working. At the end it is scored from its on-chain balances.</div>}
      </div>
      <div key={latest?.event_id ?? "none"} className={`gl-banner relative ${motion}`} role="status">
        {fresh && tone === "good" && <span className="gl-burst" aria-hidden />}
        {fresh && SFX[STAGE[stage].tone] && <span className={`gl-sfx gl-sfx--${STAGE[stage].tone}`} aria-hidden>{stage === "halted" ? "HALT!" : SFX[STAGE[stage].tone]}</span>}
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge stage={stage} />
          {action?.round != null && <span className="num text-xs text-line">round {action.round}</span>}
        </div>
        <p className="gl-bubble text-sm">{latest ? latest.summary : "No action yet."}</p>
        {action && (action.tx || action.events.some((e) => e.type === "trade_proposed")) && (
          <button type="button" className="gl-link mt-1" onClick={() => onInspect(action)}>Inspect action{action.tx?.tx_hash ? " and transaction" : ""} →</button>)}
      </div>
      <AgentFlow action={action} side={side} />
    </section>
  );
}
