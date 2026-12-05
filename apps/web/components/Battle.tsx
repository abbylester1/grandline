"use client";
// Battle experience: stage, agent workflow, action timeline, transaction detail and history.
// Rules (spec): proposal ≠ approval ≠ submission ≠ confirmation; reverted is never shown as a success;
// portfolio numbers are authoritative only after reconciliation; nothing missing is filled in.
import { useEffect, useState } from "react";
import { Character, CrewEmblem, Emblem, FACTION, type Role, type Side } from "./Brand";
import { fmtPct, fmtUsd, NETWORKS, short, type BattleEvent, type CrewDetail, type DecodedLog, type Portfolio, type TxList, type TxRecord } from "@/lib/api";
import { EVENT_LABEL, EVIDENCE_LABEL, STAGE, txStage, type ActionView, type Stage } from "@/lib/battle";

const TONE: Record<string, string> = { neutral: "gl-tone-neutral", pending: "gl-tone-pending", good: "gl-tone-good", bad: "gl-tone-bad" };

export function StatusBadge({ stage }: { stage: Stage }) {
  const s = STAGE[stage];
  return <span className={`gl-badge ${TONE[s.tone]}`} data-stage={stage}>{s.label}</span>;
}

/** Raw token units -> human, using the decimals the API reports for the token. */
function fmtRaw(v: string | undefined, decimals: number, dp = 6) {
  if (v == null) return "Not available";
  const n = BigInt(v), neg = n < 0n, a = neg ? -n : n, base = 10n ** BigInt(decimals);
  const frac = (a % base).toString().padStart(decimals, "0").slice(0, dp).replace(/0+$/, "");
  return `${neg ? "-" : ""}${(a / base).toLocaleString("en-US")}${frac ? "." + frac : ""}`;
}

export function Copy({ text }: { text: string }) {
  const [ok, setOk] = useState(false);
  return <button type="button" className="gl-copy" aria-label="Copy to clipboard"
    onClick={() => { void navigator.clipboard?.writeText(text); setOk(true); setTimeout(() => setOk(false), 1200); }}>{ok ? "Copied" : "Copy"}</button>;
}

// ---------------- stage ----------------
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
        <div className="text-xs uppercase tracking-wider text-line">Last reconciled NAV</div>
        <div className="num text-3xl">{fmtUsd(portfolio?.nav)}</div>
        <div className={`num ${ret == null ? "" : ret >= 0 ? "text-up-dark" : "text-down-dark"}`}>{fmtPct(ret)} net return
          {startNav != null && <span className="text-xs text-line"> · from {fmtUsd(startNav)}</span>}</div>
        <div className="num text-xs text-line">{last ? `valued ${new Date(last.timestamp).toLocaleTimeString()} · round ${last.round}` : "not valued yet"}</div>
        {portfolio?.halted && <div className="gl-halt" role="status">Halted: balances did not reconcile with the chain. No further trades until an operator reconciles.</div>}
      </div>
      <div key={latest?.event_id ?? "none"} className={`gl-banner ${motion}`} role="status">
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge stage={stage} />
          {action?.round != null && <span className="num text-xs text-line">round {action.round}</span>}
        </div>
        <p className="mt-1 text-sm">{latest ? latest.summary : "No action yet."}</p>
        {action && (action.tx || action.events.some((e) => e.type === "trade_proposed")) && (
          <button type="button" className="gl-link mt-1" onClick={() => onInspect(action)}>Inspect action{action.tx?.tx_hash ? " and transaction" : ""} →</button>)}
      </div>
      <AgentFlow action={action} side={side} />
    </section>
  );
}

// ---------------- timeline ----------------
export function Timeline({ events, crews, onInspect, actions }: {
  events: BattleEvent[]; crews: CrewDetail[]; actions: ActionView[]; onInspect: (a: ActionView) => void;
}) {
  const [crew, setCrew] = useState("all");
  const [cls, setCls] = useState("all");
  const name = (id: string | null) => (id ? crews.find((c) => c.id === id)?.name ?? short(id) : "Battle");
  const shown = events.filter((e) => (crew === "all" || e.crew_id === crew) && (cls === "all" || e.evidence_class === cls)).slice().reverse();
  const byAction = new Map(actions.map((a) => [a.actionId, a]));
  // Fold runs of identical rows (same crew, type and text: e.g. 26 holds in a row) so real actions stay visible.
  const rows: { e: BattleEvent; n: number; first: BattleEvent }[] = [];
  for (const e of shown) {
    const last = rows.at(-1);
    if (last && !byAction.get(e.action_id)?.tx && last.e.crew_id === e.crew_id && last.e.type === e.type && last.e.summary === e.summary) { last.n++; last.first = e; }
    else rows.push({ e, n: 1, first: e });
  }
  return (
    <div>
      <div className="flex flex-wrap gap-3 p-3 text-sm">
        <label>Crew <select className="gl-select" value={crew} onChange={(e) => setCrew(e.target.value)}>
          <option value="all">All</option>{crews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label>Evidence <select className="gl-select" value={cls} onChange={(e) => setCls(e.target.value)}>
          <option value="all">All</option>{Object.entries(EVIDENCE_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <span className="num ml-auto self-center text-xs text-line">{shown.length} events</span>
      </div>
      {shown.length === 0 ? <p className="p-3 text-line">No events yet.</p> : (
        <ol className="gl-timeline">
          {rows.map(({ e, n, first }) => {
            const a = byAction.get(e.action_id);
            return (
              <li key={e.event_id} className={`gl-timeline__row${n > 1 ? " is-run" : ""}${a?.tx ? " has-tx" : ""}`} data-evidence={e.evidence_class}>
                <time className="num text-xs text-line" dateTime={e.occurred_at}>{new Date(e.occurred_at).toLocaleTimeString()}
                  {e.round != null && (n > 1 ? ` · R${first.round}–R${e.round}` : ` · R${e.round}`)}</time>
                <span className="gl-evidence">{EVIDENCE_LABEL[e.evidence_class]}</span>
                <span className="min-w-0"><b>{name(e.crew_id)}</b> · {EVENT_LABEL[e.type] ?? e.type}{n > 1 && <span className="gl-badge ml-2">×{n}</span>}<span className="block text-sm text-line">{e.summary}</span></span>
                {a && (a.tx || e.type === "trade_proposed") ? <button type="button" className="gl-link text-sm" onClick={() => onInspect(a)}>Details</button> : <span />}
              </li>);
          })}
        </ol>)}
    </div>
  );
}

// ---------------- transaction detail ----------------
function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="gl-kv"><dt>{k}</dt><dd className="num">{children ?? "Not available"}</dd></div>;
}

export function ActionDetail({ action, txs, crewName, onClose }: { action: ActionView; txs: TxList | null; crewName: string; onClose: () => void }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  const t = action.tx;
  const dec = Object.fromEntries((txs?.tokens ?? []).map((x) => [x.symbol, x.decimals]));
  const prop = action.events.find((e) => e.type === "trade_proposed")?.payload as TxRecord["proposal"] | undefined;
  const transfers = (t?.logs ?? []).filter((l) => l.name === "Transfer");
  const spent = transfers.find((l) => String(l.from_).toLowerCase() === t?.executor_address?.toLowerCase());
  const got = transfers.find((l) => String(l.to).toLowerCase() === t?.executor_address?.toLowerCase());
  const explorer = txs?.explorer_tx;
  const recon = action.events.find((e) => e.type === "portfolio_reconciled");
  const gasEth = t?.gas_cost_wei ? fmtRaw(t.gas_cost_wei, 18, 9) : undefined;
  const mock = t?.state === "simulated";
  return (
    <div className="gl-drawer" role="dialog" aria-modal="true" aria-label="Action and transaction detail">
      <button className="gl-drawer__scrim" aria-label="Close" onClick={onClose} />
      <div className="gl-drawer__panel gl-battle-panel-enter">
        <div className="flex items-start justify-between gap-3">
          <div><p className="kicker">Round {action.round} · {crewName}</p><h2 className="headline text-4xl">Action detail</h2></div>
          <button className="btn btn-ghost !py-1 text-sm" onClick={onClose}>Close</button>
        </div>
        <div className="mt-2"><StatusBadge stage={action.stage} /></div>

        <h3 className="gl-h3">Lifecycle</h3>
        <ol className="gl-lifecycle">
          {action.events.map((e) => (
            <li key={e.event_id}><span className="gl-evidence">{EVIDENCE_LABEL[e.evidence_class]}</span> <b>{EVENT_LABEL[e.type] ?? e.type}</b>
              <span className="block text-sm text-line">{e.summary}</span></li>))}
          {t && <li><span className="gl-evidence">On-chain</span> <b>{STAGE[txStage(t) ?? "submitted"].label}</b>
            <span className="block text-sm text-line">{t.confirmations != null ? `${t.confirmations} of ${txs?.confirmations_required} confirmations` : "No receipt yet"}{t.checked_at && ` · checked ${new Date(t.checked_at).toLocaleTimeString()}`}{t.check_error && ` · ${t.check_error}`}</span></li>}
        </ol>

        <h3 className="gl-h3">Identifiers</h3>
        <dl>
          <Row k="Battle">#{action.actionId.split("-")[0].slice(1)}{txs?.onchain_battle_id != null && ` (on-chain battle ${txs.onchain_battle_id})`}</Row>
          <Row k="Action ID">{action.actionId}</Row>
          <Row k="Proposal ID">{action.events.find((e) => e.agent_proposal_id)?.agent_proposal_id}</Row>
          <Row k="Execution ID">{t?.execution_id}</Row>
          <Row k="On-chain execution">{t?.onchain_execution_id && <span title="battle:crewId:swap index from the hook's SwapRecorded event">{short(t.onchain_execution_id, 10)}</span>}</Row>
        </dl>

        {prop && <>
          <h3 className="gl-h3">Proposal <span className="gl-evidence">Agent (off-chain)</span></h3>
          <dl>
            <Row k="Swap">{fmtRaw(prop.amount_in, 18, 6)} {prop.token_in} → {prop.token_out}</Row>
            <Row k="Minimum out">{fmtRaw(prop.minimum_amount_out, 18, 9)} {prop.token_out}</Row>
            <Row k="Slippage limit">{prop.slippage_bps} bps</Row>
          </dl></>}

        {t && <>
          <h3 className="gl-h3">Transaction <span className="gl-evidence">On-chain</span></h3>
          {mock ? <p className="text-sm text-line">Mock execution: no transaction was sent and nothing below exists on a chain.</p> : (
          <dl>
            <Row k="Network">{NETWORKS[t.chain_id] ?? "Unknown network"} · chain {t.chain_id}</Row>
            <Row k="Hash">{t.tx_hash ? <span className="flex flex-wrap items-center gap-2"><span className="break-all">{t.tx_hash}</span><Copy text={t.tx_hash} />
              {explorer && <a className="gl-link" href={`${explorer}${t.tx_hash}`} target="_blank" rel="noreferrer">Explorer ↗</a>}</span> : "No hash: not submitted"}</Row>
            <Row k="Status">{STAGE[txStage(t) ?? "submitted"].label}{t.engine_result === "failed" && t.engine_error && ` · ${t.engine_error}`}</Row>
            <Row k="Method">BattleExecutor.swap</Row>
            <Row k="From (operator)">{t.from_ && short(t.from_, 8)}</Row>
            <Row k="Executor contract">{t.executor_address && short(t.executor_address, 8)}</Row>
            <Row k="Block">{t.block_number != null && <>{t.block_number.toLocaleString("en-US")} · index {t.transaction_index}</>}</Row>
            <Row k="Spent (Transfer log)">{spent && `${fmtRaw(String(spent.value), dec[String(spent.token)] ?? 18)} ${spent.token}`}</Row>
            <Row k="Received (Transfer log)">{got && `${fmtRaw(String(got.value), dec[String(got.token)] ?? 18, 9)} ${got.token}`}</Row>
            {t.fill && spent && BigInt(t.fill.amount_in) / 10n ** 12n !== BigInt(String(spent.value)) && dec[String(spent.token)] === 6 && (
              <Row k="Engine recorded"><span className="text-crimson">{fmtRaw(t.fill.amount_in, 18, 6)} {t.fill.token_in}: differs from the log (partial fill)</span></Row>)}
            <Row k="Gas">{t.gas_used != null && <>{t.gas_used.toLocaleString("en-US")} gas × {fmtRaw(t.effective_gas_price, 9, 4)} gwei = {gasEth} ETH (paid by operator)</>}</Row>
            <Row k="Pool">{txs?.pool_id && short(txs.pool_id, 8)} · fee {String((t.logs ?? []).find((l) => l.name === "Swap")?.fee ?? "n/a")}</Row>
            <Row k="Hook">{txs?.hook_address && short(txs.hook_address, 8)}</Row>
          </dl>)}
          {!!t.logs?.length && <>
            <h3 className="gl-h3">Contract events in this transaction</h3>
            <ul className="gl-logs">{t.logs.map((l) => <LogLine key={l.log_index} l={l} dec={dec} />)}</ul></>}
        </>}

        <h3 className="gl-h3">Portfolio</h3>
        {recon ? <p className="text-sm">Reconciled against the executor&apos;s on-chain balances: NAV {fmtUsd(Number(recon.payload.nav))}, {fmtPct(Number(recon.payload.net_return_pct))}, valued {new Date(String(recon.payload.valued_at)).toLocaleTimeString()}.</p>
          : <p className="text-sm text-line">{action.stage === "halted" ? "Did not reconcile: the crew was halted." : "Not reconciled for this action."}</p>}
      </div>
    </div>
  );
}

function LogLine({ l, dec }: { l: DecodedLog; dec: Record<string, number> }) {
  const d = (s: unknown, sym?: string) => (sym && dec[sym] != null ? fmtRaw(String(s), dec[sym], 9) : String(s));
  let text = "";
  if (l.name === "Transfer") text = `${d(l.value, String(l.token))} ${l.token} ${short(String(l.from_), 4)} → ${short(String(l.to), 4)}`;
  else if (l.name === "Swap") text = `pool swap · amount0 ${String(l.amount0)} · amount1 ${String(l.amount1)} · tick ${String(l.tick)}`;
  else if (l.name === "SwapRecorded") text = `hook recorded swap #${String(l.index)} for executor ${short(String(l.executor), 4)}`;
  else if (l.name === "Executed") text = `requested in ${String(l.amount_in_requested)} · out ${String(l.amount_out)} (raw units)`;
  return <li><b>{l.name}</b> <span className="num text-xs text-line">log {l.log_index} · {short(l.address, 4)}</span><span className="block text-sm">{text}</span></li>;
}

// ---------------- history ----------------
export function TxHistory({ txs, crews, actions, onInspect }: { txs: TxList | null; crews: CrewDetail[]; actions: ActionView[]; onInspect: (a: ActionView) => void }) {
  const list = txs?.transactions ?? [];
  if (!txs) return <p className="p-3 text-line">Loading transactions…</p>;
  if (!list.length) return <p className="p-3 text-line">No execution attempts yet.</p>;
  const name = (id: string) => crews.find((c) => c.id === id)?.name ?? short(id);
  const byAction = new Map(actions.map((a) => [a.actionId, a]));
  return (
    <div className="overflow-x-auto">
      <table className="gl-table num">
        <thead><tr><th>Round</th><th>Crew</th><th>Status</th><th>Confirmations</th><th>Block</th><th>Tx</th><th /></tr></thead>
        <tbody>{list.slice().reverse().map((t) => {
          const a = byAction.get(t.action_id);
          return (
            <tr key={t.execution_id}>
              <td>{t.round}</td><td className="font-ui">{name(t.crew_id)}</td>
              <td>{a ? <StatusBadge stage={a.stage} /> : t.state}</td>
              <td>{t.confirmations ?? "-"}</td><td>{t.block_number ?? "-"}</td>
              <td>{t.tx_hash && t.state !== "simulated" ? <a className="gl-link" href={`${txs.explorer_tx}${t.tx_hash}`} target="_blank" rel="noreferrer">{short(t.tx_hash, 4)}</a> : <span className="text-line">{t.state === "simulated" ? "mock" : "none"}</span>}</td>
              <td>{a && <button className="gl-link" onClick={() => onInspect(a)}>Details</button>}</td>
            </tr>);
        })}</tbody>
      </table>
    </div>
  );
}
