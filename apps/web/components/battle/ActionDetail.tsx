"use client";
import { useEffect, useRef } from "react";
import { fmtPct, fmtUsd, NETWORKS, short, type DecodedLog, type TxList, type TxRecord } from "@/lib/api";
import { EVENT_LABEL, EVIDENCE_LABEL, STAGE, txStage, type ActionView } from "@/lib/battle";
import { Character, Emblem, type Side } from "../Brand";
import { play } from "@/lib/sfx";
import { Copy, fmtRaw, StatusBadge } from "./shared";

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return <div className="gl-kv"><dt>{k}</dt><dd className="num">{children ?? "Not available"}</dd></div>;
}

export function ActionDetail({ action, txs, crewName, side = "A", onClose }: { action: ActionView; txs: TxList | null; crewName: string; side?: Side; onClose: () => void }) {
  // Native modal dialog: the page behind becomes inert and Tab stays inside. Focus goes to Close on open
  // and back to the control that opened it on close.
  const ref = useRef<HTMLDialogElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    const d = ref.current;
    if (d && !d.open) d.showModal();
    closeRef.current?.focus();
    if (STAGE[action.stage].tone === "good") play("stamp");
    return () => { d?.close(); opener?.focus(); };
  }, []);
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
  const has = (x: string) => action.events.some((e) => e.type === x);
  const tone = STAGE[action.stage].tone;
  // The 4-step story: what each agent did, in plain words. Detail sections below keep every proof.
  const steps: { who: string; art: "navigator" | "trader" | "riskmaster" | null; text: string; state: "done" | "no" | "wait" }[] = [
    { who: "Navigator", art: "navigator", text: String(action.events.find((e) => e.type === "signal_detected")?.payload.signal ?? "Read the pool"), state: has("signal_detected") ? "done" : "wait" },
    { who: "Trader", art: "trader", text: has("no_trade") ? "No trade" : prop ? `${fmtRaw(prop.amount_in, 18, 4)} ${prop.token_in} → ${prop.token_out}` : "Waiting", state: has("no_trade") ? "no" : prop ? "done" : "wait" },
    { who: "Riskmaster", art: "riskmaster", text: has("trade_rejected") ? "Rejected" : has("trade_approved") ? "Approved" : "Waiting", state: has("trade_rejected") ? "no" : has("trade_approved") ? "done" : "wait" },
    { who: "Chain", art: null, text: t ? STAGE[txStage(t) ?? "submitted"].label : "Not sent", state: !t ? "wait" : tone === "bad" ? "no" : tone === "good" ? "done" : "wait" },
  ];
  const headline = got && spent ? `Swapped ${fmtRaw(String(spent.value), dec[String(spent.token)] ?? 18, 4)} ${spent.token} → ${fmtRaw(String(got.value), dec[String(got.token)] ?? 18, 6)} ${got.token}`
    : prop ? `Proposed ${fmtRaw(prop.amount_in, 18, 4)} ${prop.token_in} → ${prop.token_out}` : STAGE[action.stage].label;
  return (
    <dialog ref={ref} className="gl-drawer" aria-labelledby="action-detail-title"
      onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => e.target === ref.current && onClose()}>
      <div className="gl-drawer__panel gl-battle-panel-enter">
        <div className="flex items-start justify-between gap-3">
          <div><p className="kicker">Round {action.round} · {crewName}</p><h2 id="action-detail-title" className="headline text-4xl">Action detail</h2></div>
          <button ref={closeRef} type="button" className="btn btn-ghost !py-1 text-sm" onClick={onClose}>Close</button>
        </div>
        <div className="mt-2"><StatusBadge stage={action.stage} /></div>

        <section className="gl-story-strip" aria-label="What happened">
          <p className="gl-story-strip__head">{headline}{t?.block_number != null && <span className="num text-sm"> · block {t.block_number.toLocaleString("en-US")}</span>}</p>
          {tone !== "neutral" && <span className={`stamp gl-detail-stamp ${tone === "bad" ? "" : "gl-detail-stamp--good"}`} aria-hidden>{tone === "good" ? "Confirmed" : tone === "bad" ? "Stopped" : "Pending"}</span>}
          <ol>
            {steps.map((s, i) => (
              <li key={s.who} data-state={s.state} style={{ animationDelay: `${i * 120}ms` }}>
                {s.art ? <Character role={s.art} side={side} className="gl-story-strip__art" /> : <Emblem decorative className="gl-story-strip__art gl-flow__exec" />}
                <b>{s.who}</b><span>{s.text}</span>
              </li>))}
          </ol>
        </section>

        <details className="gl-more"><summary>Lifecycle ({action.events.length + (t ? 1 : 0)} steps)</summary>
        <ol className="gl-lifecycle">
          {action.events.map((e) => (
            <li key={e.event_id}><span className="gl-evidence">{EVIDENCE_LABEL[e.evidence_class]}</span> <b>{EVENT_LABEL[e.type] ?? e.type}</b>
              <span className="block text-sm text-line">{e.summary}</span></li>))}
          {t && <li><span className="gl-evidence">On-chain</span> <b>{STAGE[txStage(t) ?? "submitted"].label}</b>
            <span className="block text-sm text-line">{t.confirmations != null ? `${t.confirmations} of ${txs?.confirmations_required} confirmations` : "No receipt yet"}{t.checked_at && ` · checked ${new Date(t.checked_at).toLocaleTimeString()}`}{t.check_error && ` · ${t.check_error}`}</span></li>}
        </ol></details>

        <details className="gl-more"><summary>Identifiers</summary>
        <dl>
          <Row k="Battle">#{action.actionId.split("-")[0].slice(1)}{txs?.onchain_battle_id != null && ` (on-chain battle ${txs.onchain_battle_id})`}</Row>
          <Row k="Action ID">{action.actionId}</Row>
          <Row k="Proposal ID">{action.events.find((e) => e.agent_proposal_id)?.agent_proposal_id}</Row>
          <Row k="Execution ID">{t?.execution_id}</Row>
          <Row k="On-chain execution">{t?.onchain_execution_id && <span title="battle:crewId:swap index from the hook's SwapRecorded event">{short(t.onchain_execution_id, 10)}</span>}</Row>
        </dl></details>

        {prop && <>
          <h3 className="gl-h3">Proposal <span className="gl-evidence">Agent (off-chain)</span></h3>
          <dl>
            <Row k="Swap">{fmtRaw(prop.amount_in, 18, 6)} {prop.token_in} → {prop.token_out}</Row>
            <Row k="Minimum out">{fmtRaw(prop.minimum_amount_out, 18, 9)} {prop.token_out}</Row>
            <Row k="Slippage limit">{prop.slippage_bps} bps</Row>
          </dl></>}

        {t && <>
          <details className="gl-more" open={!!t.tx_hash && !mock}><summary>Transaction <span className="gl-evidence">On-chain</span></summary>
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
          </dl>)}</details>
          {!!t.logs?.length && <details className="gl-more"><summary>Contract events ({t.logs.length})</summary>
            <ul className="gl-logs">{t.logs.map((l) => <LogLine key={l.log_index} l={l} dec={dec} />)}</ul></details>}
        </>}

        <h3 className="gl-h3">Portfolio</h3>
        {recon ? <p className="text-sm">Reconciled against the executor&apos;s on-chain balances: NAV {fmtUsd(Number(recon.payload.nav))}, {fmtPct(Number(recon.payload.net_return_pct))}, valued {new Date(String(recon.payload.valued_at)).toLocaleTimeString()}.</p>
          : <p className="text-sm text-line">{action.stage === "halted" ? "Did not reconcile: the crew was halted." : "Not reconciled for this action."}</p>}
      </div>
    </dialog>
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
