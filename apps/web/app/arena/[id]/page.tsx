"use client";
import { BattleError } from "@/components/States";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { NavChart } from "@/components/NavChart";
import { ActionDetail, CrewStage, Timeline, TxHistory } from "@/components/Battle";
import { CrewEmblem, type Side } from "@/components/Brand";
import { api, fmtUnits, NETWORKS, short, type Battle, type Economy, type EnsCrew, type Leaderboard, type Me, type Portfolio, type TxList } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { arenaState, groupActions, phaseOf, useEventFeed, type ActionView } from "@/lib/battle";
import { COPY, friendly } from "@/lib/messages";
import { usePoll } from "@/lib/hooks";

// ENS text records are untrusted: only render http(s) links (blocks javascript: and data: URLs).
const httpUrl = (u?: string) => { try { const p = new URL(u ?? ""); return p.protocol === "https:" || p.protocol === "http:" ? p.href : null; } catch { return null; } };

const CHAIN_NAMES: Record<number, string> = { 1: "Ethereum", 8453: "Base", 84532: "Base Sepolia", 11155111: "Sepolia" };

type Tab = "timeline" | "transactions" | "risk" | "economy" | "ens";
const TABS: [Tab, string][] = [["timeline", "Action timeline"], ["transactions", "Transactions"], ["risk", "Risk & failures"], ["economy", "Agent economy"], ["ens", "ENS identity"]];
const hbar = (tinybar: string) => (Number(tinybar) / 1e8).toFixed(4);

export default function Arena() {
  const { id } = useParams<{ id: string }>();
  const auth = useAuth();
  const battle = usePoll(() => api<Battle>(`/battles/${id}`), 2500, [id]);
  const b = battle.data;
  const crews = useMemo(() => b?.crew_details ?? [], [b]);
  const board = usePoll(() => api<Leaderboard>(`/battles/${id}/leaderboard`), 5000, [id]);
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated]);
  const live = b && b.status !== "CREATED" && b.status !== "CREWS_REGISTERED";
  const key = crews.map((c) => c.id).join(",");
  const portfolios = usePoll(async () => (live ? Promise.all(crews.map((c) => api<Portfolio>(`/crews/${c.id}/portfolio`).catch(() => null))) : []), 3000, [key, live]);
  const econ = usePoll(async () => Promise.all(crews.map((c) => api<Economy>(`/crews/${c.id}/economy`).catch(() => null))), 15000, [key]);
  const ensNames = crews.map((c) => `${c.name.toLowerCase().replace(/[^a-z0-9]/g, "")}.grandline.eth`);
  const ens = usePoll(async () => Promise.all(ensNames.map((n) => api<EnsCrew>(`/ens/crews/${n}`).catch(() => null))), 60000, [key]);
  const txs = usePoll(() => api<TxList>(`/battles/${id}/transactions`), 4000, [id]);
  const feed = useEventFeed(id);
  const actions = useMemo(() => groupActions(feed.events, txs.data?.transactions ?? []), [feed.events, txs.data]);
  const [tab, setTab] = useState<Tab>("timeline");
  const [open, setOpen] = useState<ActionView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [auto, setAuto] = useState(false);
  const busy = useRef(false);

  const isCreator = !!(b && me.data && me.data.id === b.creator_id);
  async function act(path: string) {
    if (busy.current) return;
    busy.current = true; setErr(null);
    try { await api(`/battles/${id}/${path}`, { method: "POST", headers: await auth.headers() }); await battle.refresh(); await board.refresh(); }
    catch (e) { setErr(friendly(e)); setAuto(false); }
    finally { busy.current = false; }
  }
  useEffect(() => {
    if (!auto || b?.status !== "ACTIVE") return;
    const t = setInterval(() => void act("rounds"), 3000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auto, b?.status]);
  // Keep an open detail panel current as its transaction gets more confirmations.
  const openLive = open ? actions.find((a) => a.actionId === open.actionId) ?? open : null;

  if (battle.error && !b) return <BattleError id={id} error={battle.error} />;
  if (!b) return <div className="arena-dark min-h-[60vh] p-10" aria-busy="true"><div className="gl-skeleton h-10 w-64" /><div className="gl-skeleton mt-4 h-64 w-full" /></div>;

  const phase = phaseOf(b);
  const P = portfolios.data ?? [];
  const remaining = b.end_time ? Math.max(0, Math.floor((new Date(b.end_time).getTime() - new Date(b.server_time).getTime()) / 1000)) : b.rules.duration_seconds;
  const latestFor = (cid: string) => actions.filter((a) => a.crewId === cid).at(-1);
  const risk = feed.events.filter((e) => e.type === "trade_rejected" || e.type === "crew_halted" || e.type === "execution_failed");
  const side = (i: number): Side => (i === 0 ? "A" : "B");
  const winner = board.data?.winner ? crews.find((c) => c.id === board.data!.winner) : null;
  const haltedNames = crews.filter((_, i) => P[i]?.halted).map((c) => c.name);
  const st = arenaState(b, { haltedNames, winnerName: winner?.name ?? null });
  const stale = feed.lastOk && Date.now() - feed.lastOk.getTime() > 10_000;
  const network = NETWORKS[b.chain_id] ?? `chain ${b.chain_id}`;

  return (
    <div className="arena-dark gl-sea min-h-screen"><div className="mx-auto max-w-7xl px-4 py-4">
      {b.mode === "mock" && (
        <div className="mb-3 border-2 border-crimson bg-paper px-3 py-2 text-center text-sm uppercase tracking-widest text-crimson" role="status">
          Mock execution: simulated market and fills. No funds, no on-chain trades.
        </div>)}

      {/* A. Battle header */}
      <header className="gl-battle-head">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="headline text-5xl">Battle #{b.id}</h1>
          <span className={st.tone === "live" ? "stamp" : "gl-badge gl-tone-neutral"}>{st.label}</span>
        </div>
        {st.key === "live" && <span className="num gl-timer" aria-label="Time left">{Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}</span>}
        <span className={`num gl-feed ${stale || feed.error ? "is-bad" : ""}`} role="status">
          {feed.error ? "Feed disconnected, retrying" : stale ? "Feed delayed" : feed.lastOk ? `${st.key === "live" ? "Live" : "Updated"} · ${feed.lastOk.toLocaleTimeString()}` : "Connecting…"}</span>
        <ul className="gl-chips" aria-label="Battle summary">
          {([["Network", network], ["Round", b.round], ["Capital", `${fmtUnits(b.starting_capital, 0)} USDC each`]] as const).map(([k, v]) => (
            <li key={k} className="gl-chip"><span>{k}</span> <b className="num">{v}</b></li>))}
        </ul>
        <details className="gl-rules">
          <summary>Rules and how this battle works</summary>
          <ul className="gl-chips" aria-label="Battle rules">
            {([["Max trade", `${b.rules.max_trade_usdc} USDC`], ["Slippage", `≤ ${b.rules.max_slippage_bps} bps`], ["Drawdown", `≤ ${b.rules.max_drawdown_bps / 100}%`], ["Pool", short(b.pool_id, 6)]] as const).map(([k, v]) => (
              <li key={k} className="gl-chip" title={k === "Pool" ? b.pool_id : undefined}><span>{k}</span> <b className="num">{v}</b></li>))}
          </ul>
          <ol className="gl-how">
            <li><b>Read.</b> The Navigator reads the pool price and gives a signal: buy, hold or sell.</li>
            <li><b>Propose.</b> The Trader sizes one swap within the rules.</li>
            <li><b>Veto.</b> The Riskmaster can only say no. Models propose, code decides.</li>
            <li><b>Execute and verify.</b> The swap goes through the Uniswap v4 hook, then the API checks balances against the chain. A crew that disagrees with the chain is halted.</li>
          </ol>
        </details>
      </header>

      {isCreator && (
        <div className="gl-controls">
          <span className="uppercase tracking-wider">Creator controls</span>
          <button className="btn btn-ghost !py-1" disabled={b.status !== "CREWS_REGISTERED"} title="Available when both crews have joined" onClick={() => act("start")}>Start</button>
          <button className="btn btn-ghost !py-1" disabled={st.key !== "live"} title="Runs while the trading window is open" onClick={() => act("rounds")}>Run round</button>
          <button className="btn btn-ghost !py-1" disabled={st.key !== "live"} aria-pressed={auto} onClick={() => setAuto(!auto)}>{auto ? "Stop auto" : "Auto-run"}</button>
          <button className="btn btn-ghost !py-1" disabled={st.key !== "window_over"} title="Available once the trading window has ended" onClick={() => act("end")}>End</button>
          <button className="btn btn-primary !py-1" disabled={b.status !== "SETTLING"} title="Available after End" onClick={() => act("settle")}>Settle</button>
        </div>)}
      {err && <p className="gl-alert" role="alert">{err}</p>}

      {/* Lifecycle panels */}
      {phase === "LOBBY" && (
        <section className="gl-intro gl-battle-panel-enter">
          <p className="kicker">Before the battle</p>
          <div className="mt-2 flex flex-wrap items-center justify-center gap-6">
            {[0, 1].map((i) => <div key={i} className="flex items-center gap-3"><CrewEmblem side={side(i)} className="h-16 w-16" label={crews[i]?.name} />
              <span className="headline text-3xl">{crews[i]?.name ?? "Open seat"}</span>{i === 0 && <span className="headline gl-vs ml-6 text-4xl text-crimson" aria-hidden>VS</span>}</div>)}
          </div>
          <p className="mt-3 text-center text-sm text-line">Waiting for {crews.length < 2 ? `${2 - crews.length} more crew(s)` : "the creator to start"}. Tokens: {b.rules.allowed_tokens.join(", ")} · {Math.round(b.rules.duration_seconds / 60)} min.</p>
          {crews.length < 2 && <p className="mt-2 text-center"><Link className="gl-link" href="/lobby">Join from the lobby</Link></p>}
        </section>)}
      {(st.key === "window_over" || st.key === "settling") && (
        <section className="gl-intro" role="status"><p className="headline text-3xl">{st.title}</p>
          <p className="text-sm text-line">{st.detail}{!isCreator && " Only the person who created this battle can end and settle it."}</p></section>)}
      {phase === "BATTLE_COMPLETED" && !winner && <section className="gl-intro" role="status"><p className="headline text-3xl">{st.title}</p><p className="text-sm text-line">{st.detail}</p></section>}
      {phase === "BATTLE_COMPLETED" && winner && (
        <section className="gl-intro gl-battle-reveal">
          <p className="kicker">Battle complete</p>
          <div className="mt-2 flex items-center justify-center gap-4"><CrewEmblem side={side(crews.indexOf(winner))} className="h-20 w-20" label={winner.name} />
            <span className="stamp text-3xl">Winner: {winner.name}</span></div>
          <p className="mt-2 text-center text-sm text-line">Best net return wins. Tie? Smaller dip wins. <Link className="gl-link" href={`/bounty/${b.id}`}>Bounty poster</Link></p>
        </section>)}

      {live && crews.length === 2 && (
        <section className="gl-score" aria-label="Score">
          <span className="gl-score__vs" aria-hidden>VS</span>
          {crews.map((c, i) => { const r = board.data?.ranking.find((x) => x.crew_id === c.id); const pct = r?.net_return_pct ?? P[i]?.net_return_pct;
            const lead = board.data?.ranking[0]?.crew_id === c.id && board.data.ranking.length > 1 && board.data.ranking[0].net_return_pct !== board.data.ranking[1].net_return_pct;
            return (
              <div key={c.id} className={`gl-score__side gl-score__side--${side(i)}`}>
                <CrewEmblem side={side(i)} className="h-10 w-10 shrink-0" label={c.name} />
                <span className="headline text-2xl">{c.name}</span>
                <b key={pct ?? "none"} className="num gl-tick text-2xl">{pct == null ? "—" : `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`}</b>
                {lead && !P[i]?.halted && <span className="gl-badge">Leading</span>}
                {P[i]?.halted && <span className="gl-badge gl-halt-badge" title={COPY.halted(c.name)}>Halted</span>}
              </div>); })}
        </section>)}

      {/* B. Arena stage + C. intelligence */}
      {live && (
        <div className="gl-stage">
          {crews[0] && <CrewStage crew={crews[0]} side="A" portfolio={P[0] ?? null} action={latestFor(crews[0].id)} startNav={P[0]?.start_nav}
            fresh={!!latestFor(crews[0].id)?.events.some((e) => feed.fresh.has(e.event_id))} onInspect={setOpen} />}
          <section className="gl-center" aria-label="Net return by round">
            <div className="text-xs uppercase tracking-wider text-line">Net return by round · reconciled snapshots</div>
            <NavChart series={P.filter((x): x is Portfolio => !!x)} labels={crews.map((c) => c.name)}
              crewIds={crews.map((c) => c.id)} actions={actions} onInspect={setOpen} />
            <p className="mt-2 text-xs text-line">Priced at the pool&apos;s own rate. On a thin testnet pool, big buys move it.</p>
          </section>
          {crews[1] && <CrewStage crew={crews[1]} side="B" portfolio={P[1] ?? null} action={latestFor(crews[1].id)} startNav={P[1]?.start_nav}
            fresh={!!latestFor(crews[1].id)?.events.some((e) => feed.fresh.has(e.event_id))} onInspect={setOpen} />}
        </div>)}

      <div className="gl-tabs-wrap">
        <div role="tablist" aria-label="Battle activity" className="gl-tabs" onKeyDown={(e) => {
          // WAI-ARIA tabs: arrows move and select, Home/End jump; only the selected tab is in the Tab order.
          const keys = TABS.map(([k]) => k), i = keys.indexOf(tab);
          const next = e.key === "ArrowRight" ? (i + 1) % keys.length : e.key === "ArrowLeft" ? (i - 1 + keys.length) % keys.length
            : e.key === "Home" ? 0 : e.key === "End" ? keys.length - 1 : -1;
          if (next < 0) return;
          e.preventDefault(); setTab(keys[next]); document.getElementById(`tab-${keys[next]}`)?.focus();
        }}>
          {TABS.map(([k, l]) => (
            <button key={k} id={`tab-${k}`} role="tab" type="button" aria-selected={tab === k} aria-controls="battle-tabpanel" tabIndex={tab === k ? 0 : -1}
              onClick={() => setTab(k)} className={tab === k ? "is-active" : ""}>
              {l}{k === "transactions" ? ` (${txs.data?.transactions.length ?? 0})` : k === "risk" ? ` (${risk.length})` : ""}</button>))}
        </div>
        <div className="gl-tabpanel" role="tabpanel" id="battle-tabpanel" aria-labelledby={`tab-${tab}`} tabIndex={0}>
          {tab === "timeline" && <Timeline events={feed.events} crews={crews} actions={actions} onInspect={setOpen} />}
          {tab === "transactions" && <TxHistory txs={txs.data} crews={crews} actions={actions} onInspect={setOpen} />}
          {tab === "risk" && (risk.length === 0 ? <p className="p-3 text-line">Clean sailing: nothing rejected or halted.</p> : (
            <ol className="gl-timeline">{risk.slice().reverse().map((e) => (
              <li key={e.event_id} className="gl-timeline__row"><span className="num text-xs text-line">R{e.round}</span><span className="gl-evidence">{e.type.replace("_", " ")}</span>
                <span><b>{crews.find((c) => c.id === e.crew_id)?.name}</b><span className="block text-sm text-crimson">{e.summary}</span></span><span /></li>))}</ol>))}
          {tab === "economy" && (
            <div className="grid gap-4 p-3 md:grid-cols-2">{crews.map((c, i) => { const ec = econ.data?.[i]; return (
              <div key={c.id} aria-label={`${c.name} agent economy on Hedera`}>
                <div className="text-xs uppercase tracking-wider text-line">{c.name} · Hedera testnet · separate from trading NAV</div>
                {ec && ec.entries.length ? (<>
                  <div className="num">{hbar(ec.net_tinybar)} HBAR net <span className="text-xs text-line">({hbar(ec.revenue_tinybar)} in, {hbar(ec.cost_tinybar)} out)</span></div>
                  {ec.entries.slice(-5).reverse().map((e, j) => (<div key={j} className="num text-xs text-line">{e.agent} {e.direction === "REVENUE" ? "+" : "-"}{hbar(e.amount_tinybar)} · {e.purpose}
                    {e.hashscan_url && <> · <a className="gl-link" href={e.hashscan_url} target="_blank" rel="noreferrer">HashScan</a></>}</div>))}
                </>) : <div className="text-sm text-line">No agent payments yet.</div>}
              </div>); })}</div>)}
          {tab === "ens" && (
            <div className="grid gap-4 p-3 md:grid-cols-2">{crews.map((c, i) => { const e = ens.data?.[i]; return (
              <div key={c.id} aria-label={`${c.name} ENS identity`}>
                <div className="text-xs uppercase tracking-wider text-line">{c.name} · {ensNames[i]} · live from Sepolia ENS records</div>
                {e ? (<>
                  <div className="num text-xs text-line">captain {e.captain ? short(e.captain) : "unset"}</div>
                  {e.payment_preference?.length ? <div className="num text-xs text-line">payment-preference (ENSIP-31): {e.payment_preference.map((p) => `${p.token ? short(p.token) : "native"} on ${CHAIN_NAMES[p.chain_id] ?? `chain ${p.chain_id}`}`).join(", ")}</div> : null}
                  {Object.values(e.agents).map((a) => (<div key={a.name} className="mt-2">
                    <div className="num">{a.name}</div>
                    <div className="text-sm text-line">{a.context}</div>
                    {httpUrl(a.endpoints.web) && <a className="gl-link num text-xs" href={httpUrl(a.endpoints.web)!} target="_blank" rel="noreferrer">agent-endpoint[web]</a>}
                  </div>))}
                </>) : <div className="text-sm text-line">No ENS identity registered for this crew.</div>}
              </div>); })}</div>)}
        </div>
      </div>
      {openLive && <ActionDetail action={openLive} txs={txs.data} crewName={crews.find((c) => c.id === openLive.crewId)?.name ?? ""}
        side={side(Math.max(0, crews.findIndex((c) => c.id === openLive.crewId)))} onClose={() => setOpen(null)} />}
    </div></div>
  );
}
