"use client";
import { BattleError } from "@/components/States";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { NavChart } from "@/components/NavChart";
import { ActionDetail, CrewStage, Timeline, TxHistory } from "@/components/Battle";
import { Overview } from "@/components/battle/Overview";
import { DetailsDrawer } from "@/components/battle/DetailsDrawer";
import { CrewEmblem, sideOf, type Side } from "@/components/Brand";
import { api, fmtUnits, NETWORKS, short, type Battle, type Economy, type EnsCrew, type Leaderboard, type Me, type Portfolio, type TxList } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { arenaState, groupActions, phaseOf, useEventFeed, type ActionView } from "@/lib/battle";
import { COPY, fmtDur, friendly } from "@/lib/messages";
import { usePoll } from "@/lib/hooks";

// ENS text records are untrusted: only render http(s) links (blocks javascript: and data: URLs).
const httpUrl = (u?: string) => { try { const p = new URL(u ?? ""); return p.protocol === "https:" || p.protocol === "http:" ? p.href : null; } catch { return null; } };

const CHAIN_NAMES: Record<number, string> = { 1: "Ethereum", 8453: "Base", 84532: "Base Sepolia", 11155111: "Sepolia" };

// Deployed GrandlineBattleHook on Base Sepolia (see README).
const HOOK = "0xF83c4615045a1a6801abB4119fcbbD4e743b40C0";
type Tab = "timeline" | "transactions" | "risk" | "more";
const TABS: [Tab, string][] = [["timeline", "Action timeline"], ["transactions", "Transactions"], ["risk", "Risk & failures"], ["more", "Economy & ENS"]];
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
  const ens = usePoll(async () => Promise.all(ensNames.map((n) => api<EnsCrew & { registered?: boolean }>(`/ens/crews/${n}`).then((r) => (r.registered === false ? null : r)).catch(() => null))), 60000, [key]);
  const txs = usePoll(() => api<TxList>(`/battles/${id}/transactions`), 4000, [id]);
  const feed = useEventFeed(id);
  const mock = b?.mode === "mock";
  // Mock battles must not claim on-chain checks: reword the one event whose text says so.
  // Recorded battles from a thin pool hold absurd momentum figures (+9756…%); show them as "a huge move".
  const events = useMemo(() => feed.events.map((e) => {
    const summary = e.summary.replace(/[+-]?\d{6,}(\.\d+)?%/g, "a huge move");
    return mock && summary === "Balances match the executor on-chain" ? { ...e, summary: "Simulated balances match the simulated executor" } : summary !== e.summary ? { ...e, summary } : e;
  }), [feed.events, mock]);
  const actions = useMemo(() => groupActions(events, txs.data?.transactions ?? []), [events, txs.data]);
  const [tab, setTab] = useState<Tab>("timeline");
  const [drawer, setDrawer] = useState(false);
  const [open, setOpen] = useState<ActionView | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [auto, setAuto] = useState(false);
  const busy = useRef(false);

  const isCreator = !!(b && me.data && me.data.id === b.creator_id);
  const myCrews = me.data?.crews ?? [];
  const alreadyIn = !!b?.crew_details.some((c) => myCrews.some((m) => m.id === c.id));
  const [joinCrew, setJoinCrew] = useState("");
  async function join() {
    const cid = joinCrew || myCrews[0]?.id; if (!cid || busy.current) return;
    busy.current = true; setErr(null);
    try { await api(`/battles/${id}/crews`, { headers: await auth.headers(), body: { crew_id: cid } }); await battle.refresh(); }
    catch (e) { setErr(friendly(e)); } finally { busy.current = false; }
  }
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
  // Colour follows the crew's chosen emblem; if both picked the same one, fall back to seat order so they stay distinct.
  const sides: Side[] = crews.length === 2 && sideOf(crews[0].emblem, 0) === sideOf(crews[1].emblem, 1) ? ["A", "B"] : crews.map((c, i) => sideOf(c.emblem, i));
  const side = (i: number): Side => sides[i] ?? (i === 0 ? "A" : "B");
  const winner = board.data?.winner ? crews.find((c) => c.id === board.data!.winner) : null;
  const haltedNames = crews.filter((_, i) => P[i]?.halted).map((c) => c.name);
  const st = arenaState(b, { haltedNames, winnerName: winner?.name ?? null });
  const stale = feed.lastOk && Date.now() - feed.lastOk.getTime() > 10_000;
  const network = NETWORKS[b.chain_id] ?? `chain ${b.chain_id}`;

  return (
    <div className="arena-dark gl-sea min-h-screen"><div className="mx-auto max-w-7xl px-4 py-4">
      {b.mode === "mock" && (
        <div className="mb-3 border-2 border-crimson bg-paper px-3 py-2 text-center text-sm uppercase tracking-widest text-crimson" role="status">
          Simulated battle: fake market, no funds, nothing on-chain.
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
        <span className="gl-feed">Read-only · no keys on this page</span>
        <ul className="gl-chips" aria-label="Battle summary">
          {([["Network", network], ["Round", b.round], ["Capital", `${fmtUnits(b.starting_capital, 0)} USDC each`]] as const).map(([k, v]) => (
            <li key={k} className="gl-chip"><span>{k}</span> <b className="num">{v}</b></li>))}
        </ul>
        <details className="gl-rules">
          <summary>Rules and how to play</summary>
          <ul className="gl-chips" aria-label="Battle rules">
            {([["Max trade", `${b.rules.max_trade_usdc} USDC`], ["Slippage", `≤ ${b.rules.max_slippage_bps} bps`], ["Drawdown", `≤ ${b.rules.max_drawdown_bps / 100}%`], ["Pool", short(b.pool_id, 6)]] as const).map(([k, v]) => (
              <li key={k} className="gl-chip" title={k === "Pool" ? b.pool_id : undefined}><span>{k}</span> <b className="num">{v}</b></li>))}
          </ul>
          <ol className="gl-how">
            <li><b>Build a crew.</b> Pick a name and a strategy. Your crew trades for you.</li>
            <li><b>Join a battle.</b> Two crews take a seat and start with the same money.</li>
            <li><b>Start it.</b> The person who created the battle starts it. Rounds then run on their own until the timer hits zero.</li>
            <li><b>Win it.</b> When time is up, the crew with the best return wins a bounty. Every result links to its receipt.</li>
          </ol>
        </details>
      </header>

      {live && crews.length === 2 && (() => {
        const ranking = board.data?.ranking ?? [], top = ranking[0], tied = ranking.length > 1 && ranking[0].net_return_pct === ranking[1].net_return_pct;
        const lead = top && !tied ? crews.find((c) => c.id === top.crew_id) : null;
        const swaps = txs.data?.transactions.length ?? 0;
        const timer = st.key === "live" ? `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")}` : st.label;
        const onchain = !mock && b.chain_id === 84532;
        const cards: { k: string; v: string; note: string; link?: ReactNode }[] = [
          { k: winner ? "Winner" : "Leading", v: (winner ?? lead)?.name ?? (tied ? "Level" : "—"), note: top?.net_return_pct != null ? `${top.net_return_pct >= 0 ? "+" : ""}${top.net_return_pct.toFixed(2)}% net return` : "Waiting for the first round",
            link: <span className="gl-stat__src">{mock ? "Simulated balances" : "Scored from on-chain balances"}</span> },
          { k: "Swaps confirmed", v: String(swaps), note: mock ? "Simulated, nothing on-chain" : `Through the rule hook on ${network}`,
            link: onchain ? <a className="gl-link gl-stat__src" href={`https://sepolia.basescan.org/address/${HOOK}`} target="_blank" rel="noreferrer">View hook on BaseScan ↗</a> : undefined },
          { k: "Risk events", v: String(risk.length), note: "Rejected, failed or halted", link: <button type="button" className="gl-link gl-stat__src" onClick={() => setTab("risk")}>See reasons →</button> },
          { k: st.key === "live" ? "Time left" : "Status", v: timer, note: `${fmtDur(b.rules.duration_seconds)} trading window`, link: <span className="gl-stat__src">Round {b.round}</span> },
        ];
        return (
          <ul className="gl-stats" aria-label="Battle at a glance">
            {cards.map((c) => (<li key={c.k} className="gl-stat"><span className="gl-stat__k">{c.k}</span><b className="num gl-stat__v">{c.v}</b><span className="gl-stat__n">{c.note}</span>{c.link}</li>))}
          </ul>);
      })()}

      {isCreator && st.key !== "complete" && (() => {
        const next = st.key === "ready" ? { label: "Start battle", path: "start" } : st.key === "live" ? { label: "Run next round", path: "rounds" }
          : st.key === "window_over" ? { label: "End trading", path: "end" } : st.key === "settling" ? { label: "Settle and pick the winner", path: "settle" } : null;
        return (
          <div className="gl-controls">
            <span className="uppercase tracking-wider">Your move, creator</span>
            {next ? <button className="btn btn-primary !py-1" onClick={() => act(next.path)}>{next.label}</button>
              : <span className="text-sm text-line">Start unlocks when both crews have joined.</span>}
            {st.key === "live" && crews.map((c, i) => P[i]?.halted && (
              <button key={c.id} className="btn btn-ghost !py-1" onClick={() => act(`crews/${c.id}/resync`)}
                title="Rebase this crew's books to its on-chain balances so it can trade again. Tokens that arrived without a trade are not credited.">Resync {c.name}</button>))}
            {st.key === "live" && <button className="btn btn-ghost !py-1" aria-pressed={auto} onClick={() => setAuto(!auto)} title="Runs a round every 3 seconds">{auto ? "Stop auto-run" : "Auto-run rounds"}</button>}
          </div>);
      })()}
      {err && <p className="gl-alert" role="alert">{err}</p>}
      {!!b.rounds_missed && b.rounds_missed > 0 && <p className="text-xs text-line" role="note">{b.rounds_missed} round{b.rounds_missed > 1 ? "s" : ""} did not run: rounds only advance while someone has the arena open, and the chain stops trading at the deadline.</p>}

      {/* Lifecycle panels */}
      {phase === "LOBBY" && (
        <section className="gl-intro gl-battle-panel-enter">
          <p className="kicker">Before the battle</p>
          <div className="mt-2 flex flex-wrap items-center justify-center gap-6">
            {[0, 1].map((i) => <div key={i} className="flex items-center gap-3"><CrewEmblem side={side(i)} className="h-16 w-16" label={crews[i]?.name} />
              <span className="headline text-3xl">{crews[i]?.name ?? "Open seat"}</span>{i === 0 && <span className="headline gl-vs ml-6 text-4xl text-crimson" aria-hidden>VS</span>}</div>)}
          </div>
          <p className="mt-3 text-center text-sm text-line">Waiting for {crews.length < 2 ? `${2 - crews.length} more crew(s)` : "the creator to start"}. Tokens: {b.rules.allowed_tokens.join(", ")} · {fmtDur(b.rules.duration_seconds)}.</p>
          {crews.length < 2 && auth.authenticated && myCrews.length > 0 && !alreadyIn && (
            <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
              {myCrews.length > 1 && <select className="border-2 border-ink bg-paper p-1 text-sm text-ink" aria-label="Crew to join with" value={joinCrew || myCrews[0].id} onChange={(e) => setJoinCrew(e.target.value)}>
                {myCrews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select>}
              <button className="btn btn-primary !py-1" onClick={join}>Join with {(myCrews.find((c) => c.id === (joinCrew || myCrews[0].id)) ?? myCrews[0]).name}</button>
            </div>)}
          {crews.length < 2 && auth.authenticated && myCrews.length === 0 && <p className="mt-2 text-center text-sm">You need a crew to join. <Link className="gl-link" href="/crew/new">Build one</Link>.</p>}
          {crews.length < 2 && !auth.authenticated && <p className="mt-2 text-center text-sm text-line">Log in to join with your crew.</p>}
          {crews.length < 2 && alreadyIn && <p className="mt-2 text-center text-sm text-line">Your crew is in. Waiting for an opponent. Share this page.</p>}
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
          {crews[0] && <CrewStage crew={crews[0]} side={side(0)} mock={mock} portfolio={P[0] ?? null} action={latestFor(crews[0].id)} startNav={P[0]?.start_nav}
            fresh={!!latestFor(crews[0].id)?.events.some((e) => feed.fresh.has(e.event_id))} onInspect={setOpen} />}
          <section className="gl-center" aria-label="Net return by round">
            <div className="text-xs uppercase tracking-wider text-line">Net return by round · {mock ? "simulated" : "reconciled snapshots"}</div>
            <NavChart series={P.filter((x): x is Portfolio => !!x)} labels={crews.map((c) => c.name)}
              crewIds={crews.map((c) => c.id)} actions={actions} onInspect={setOpen} />
            <p className="mt-2 text-xs text-line">Priced at the pool&apos;s own rate. On a thin testnet pool, big buys move it.</p>
          </section>
          {crews[1] && <CrewStage crew={crews[1]} side={side(1)} mock={mock} portfolio={P[1] ?? null} action={latestFor(crews[1].id)} startNav={P[1]?.start_nav}
            fresh={!!latestFor(crews[1].id)?.events.some((e) => feed.fresh.has(e.event_id))} onInspect={setOpen} />}
        </div>)}

      {live && crews.length > 0 && <Overview events={events} crews={crews} sides={crews.map((_, i) => side(i))} txs={txs.data} econ={econ.data ?? []} ens={ens.data ?? []} ensNames={ensNames}
        onOpen={(p) => { setTab(p); setDrawer(true); }} />}
      <DetailsDrawer open={drawer} onClose={() => setDrawer(false)}>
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
          {tab === "timeline" && <Timeline events={events} crews={crews} actions={actions} onInspect={setOpen} />}
          {tab === "transactions" && <TxHistory txs={txs.data} crews={crews} actions={actions} onInspect={setOpen} />}
          {tab === "risk" && (risk.length === 0 ? <p className="p-3 text-line">Clean sailing: nothing rejected or halted.</p> : (
            <ol className="gl-timeline">{risk.slice().reverse().map((e) => (
              <li key={e.event_id} className="gl-timeline__row"><span className="num text-xs text-line">R{e.round}</span><span className="gl-evidence">{e.type.replace("_", " ")}</span>
                <span><b>{crews.find((c) => c.id === e.crew_id)?.name}</b><span className="block text-sm text-crimson">{e.summary}</span></span><span /></li>))}</ol>))}
          {tab === "more" && (<>
            <p className="px-3 pt-3 text-sm text-line">Extras: each crew's Hedera agent business, and the ENS names that identify the crew and its agents.</p>
            <h3 className="headline px-3 pt-3 text-2xl">Agent economy</h3>
            <div className="grid gap-4 p-3 md:grid-cols-2">{crews.map((c, i) => { const ec = econ.data?.[i]; return (
              <div key={c.id} aria-label={`${c.name} agent economy on Hedera`}>
                <div className="text-xs uppercase tracking-wider text-line">{c.name} · Hedera testnet · separate from trading NAV</div>
                {ec && ec.entries.length ? (<>
                  <div className="num">{hbar(ec.net_tinybar)} HBAR net <span className="text-xs text-line">({hbar(ec.revenue_tinybar)} in, {hbar(ec.cost_tinybar)} out)</span></div>
                  {ec.entries.slice(-5).reverse().map((e, j) => (<div key={j} className="num text-xs text-line">{e.agent} {e.direction === "REVENUE" ? "+" : "-"}{hbar(e.amount_tinybar)} · {e.purpose}
                    {httpUrl(e.hashscan_url ?? undefined) && <> · <a className="gl-link" href={httpUrl(e.hashscan_url ?? undefined)!} target="_blank" rel="noreferrer">HashScan</a></>}</div>))}
                </>) : <div className="text-sm text-line">No agent payments. Only crews whose Navigator has a Hedera account (the demo crew Red Tide) run a business.</div>}
              </div>); })}</div>
                      <h3 className="headline px-3 text-2xl">ENS identity</h3>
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
                </>) : <div className="text-sm text-line">No ENS names yet. Crew and agent names are registered by the operator, so a new crew has none.</div>}
              </div>); })}</div></>)}
        </div>
      </div>
      </DetailsDrawer>
      {openLive && <ActionDetail action={openLive} txs={txs.data} crewName={crews.find((c) => c.id === openLive.crewId)?.name ?? ""}
        side={side(Math.max(0, crews.findIndex((c) => c.id === openLive.crewId)))} onClose={() => setOpen(null)} />}
    </div></div>
  );
}
