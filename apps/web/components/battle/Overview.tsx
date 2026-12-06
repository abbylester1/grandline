"use client";
// Battle overview: five small cards in plain words. Every full list stays one click away in the details drawer.
import type { ReactNode } from "react";
import { short, type BattleEvent, type CrewDetail, type Economy, type EnsCrew, type TxList, type TxRecord } from "@/lib/api";
import { CrewEmblem, type Side } from "../Brand";
import { fmtRaw } from "./shared";

export type Panel = "timeline" | "transactions" | "risk" | "more";
const CHAIN: Record<number, string> = { 84532: "Base Sepolia", 11155111: "Sepolia", 8453: "Base", 1: "Ethereum" };
const hbar = (t: string) => (Number(t) / 1e8).toFixed(2);

function Card({ title, sub, big, children, action, onAction }: { title: string; sub: string; big?: string; children?: ReactNode; action: string; onAction: () => void }) {
  return (
    <section className="gl-card" aria-label={title}>
      <header><h3 className="headline text-2xl">{title}</h3><p>{sub}</p></header>
      <div className="gl-card__body">{big && <b className="num gl-card__big">{big}</b>}{children}</div>
      <footer><button type="button" className="gl-link" onClick={onAction}>{action} →</button></footer>
    </section>);
}

export function Overview({ events, crews, sides, txs, econ, ens, ensNames, onOpen }: {
  events: BattleEvent[]; crews: CrewDetail[]; sides: Side[]; txs: TxList | null; econ: (Economy | null)[]; ens: (EnsCrew | null)[]; ensNames: string[]; onOpen: (p: Panel) => void;
}) {
  const dec = Object.fromEntries((txs?.tokens ?? []).map((t) => [t.symbol, t.decimals]));
  // Amounts come from the swap's own Transfer logs (the engine's fill uses a different scale), as in the transaction detail.
  const moved = (t: TxRecord) => {
    const ex = t.executor_address?.toLowerCase(), tr = (t.logs ?? []).filter((l) => l.name === "Transfer");
    const spent = tr.find((l) => String(l.from_).toLowerCase() === ex), got = tr.find((l) => String(l.to).toLowerCase() === ex);
    return spent && got ? `${fmtRaw(String(spent.value), dec[String(spent.token)] ?? 18, 2)} ${spent.token} → ${fmtRaw(String(got.value), dec[String(got.token)] ?? 18, 5)} ${got.token}` : "Swap confirmed";
  };
  const mine = (cid: string, type: string) => events.filter((e) => e.crew_id === cid && e.type === type);
  const crewName = (id: string) => crews.find((c) => c.id === id)?.name ?? "";
  const done = (txs?.transactions ?? []).filter((t) => t.engine_result === "confirmed" && t.state !== "simulated");
  const recent = done.slice(-3).reverse();
  const risk = events.filter((e) => e.type === "trade_rejected" || e.type === "execution_failed" || e.type === "crew_halted");
  const blocked = risk.filter((e) => e.type === "execution_failed"), rejected = risk.filter((e) => e.type === "trade_rejected"), halted = risk.filter((e) => e.type === "crew_halted");
  return (
    <div className="gl-cards">
      <Card title="What happened" sub="Each crew in one line" action={`View all ${events.length} events`} onAction={() => onOpen("timeline")}>
        <ul className="gl-rows">{crews.map((c, i) => {
          const swaps = done.filter((t) => t.crew_id === c.id).length, holds = mine(c.id, "signal_detected").filter((e) => e.payload.signal === "HOLD").length;
          const h = mine(c.id, "crew_halted")[0];
          return (<li key={c.id}><CrewEmblem side={sides[i] ?? "A"} className="h-8 w-8 shrink-0" label={c.name} />
            <div><b className="font-ui">{c.name}</b>
              <span className="gl-sentence">{swaps ? `${swaps} swap${swaps > 1 ? "s" : ""} confirmed` : "No swaps"}{holds ? `, held ${holds} time${holds > 1 ? "s" : ""}` : ""}{h ? `, halted in round ${h.round}` : ""}</span></div></li>); })}</ul>
      </Card>

      <Card title="Trades" sub="Confirmed on the chain" big={String(done.length)} action="All transactions" onAction={() => onOpen("transactions")}>
        {recent.length === 0 ? <p className="gl-sentence">No confirmed swaps yet.</p> : (
          <ul className="gl-rows">{recent.map((t) => (
            <li key={t.execution_id}><span className="num gl-pill">R{t.round}</span>
              <div><b className="font-ui">{crewName(t.crew_id)}</b>
                <span className="gl-sentence">{moved(t)}</span></div>
              {t.tx_hash && txs && <a className="gl-link ml-auto text-xs" href={`${txs.explorer_tx}${t.tx_hash}`} target="_blank" rel="noreferrer">Receipt ↗</a>}</li>))}</ul>)}
      </Card>

      <Card title="Risk" sub="Why something did not go through" big={String(risk.length)} action="See each event" onAction={() => onOpen("risk")}>
        {risk.length === 0 ? <p className="gl-sentence">Clean sailing: nothing rejected or halted.</p> : (
          <ul className="gl-rows">
            {blocked.length > 0 && <li><span className="num gl-pill">{blocked.length}</span><span className="gl-sentence">swaps blocked: the test run failed, so nothing was sent</span></li>}
            {rejected.length > 0 && <li><span className="num gl-pill">{rejected.length}</span><span className="gl-sentence">trades turned down by the Riskmaster</span></li>}
            {halted.length > 0 && <li><span className="num gl-pill">{halted.length}</span><span className="gl-sentence">crew halted: its books did not match the chain</span></li>}
          </ul>)}
      </Card>

      <Card title="Agent business" sub="Hedera testnet, separate from trading" action="Payments and receipts" onAction={() => onOpen("more")}>
        <ul className="gl-rows">{crews.map((c, i) => { const e = econ[i]; const rev = Number(e?.revenue_tinybar ?? 0), cost = Number(e?.cost_tinybar ?? 0), tot = rev + cost; const link = e?.entries.at(-1)?.hashscan_url;
          return (<li key={c.id} className="gl-biz"><CrewEmblem side={sides[i] ?? "A"} className="h-8 w-8 shrink-0" label={c.name} />
            <div className="min-w-0 flex-1"><b className="font-ui">{c.name}</b>
              {e && e.entries.length ? (<>
                <span className="gl-sentence"><b className="num">{hbar(e.net_tinybar)} HBAR</b> net · {hbar(e.revenue_tinybar)} earned, {hbar(e.cost_tinybar)} spent</span>
                <span className="gl-bar" aria-hidden><i style={{ width: `${tot ? (rev / tot) * 100 : 0}%` }} /></span></>) : <span className="gl-sentence">No agent business</span>}</div>
            {link && <a className="gl-link text-xs" href={link} target="_blank" rel="noreferrer">HashScan ↗</a>}</li>); })}</ul>
      </Card>

      <Card title="Identity" sub="ENS names, read live from Sepolia" action="All names and records" onAction={() => onOpen("more")}>
        <ul className="gl-rows">{crews.map((c, i) => { const e = ens[i]; const pref = e?.payment_preference?.[0];
          return (<li key={c.id}><CrewEmblem side={sides[i] ?? "A"} className="h-8 w-8 shrink-0" label={c.name} />
            <div><b className="num text-sm">{ensNames[i]}</b>
              <span className="gl-sentence">{e ? `${Object.keys(e.agents).length} agents verified${pref ? ` · accepts USDC on ${CHAIN[pref.chain_id] ?? `chain ${pref.chain_id}`}` : ""}` : "No ENS names yet"}</span></div></li>); })}</ul>
      </Card>
    </div>);
}
