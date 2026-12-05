"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NavChart } from "@/components/NavChart";
import { type Role, type Side } from "@/components/Brand";
import { CrewHeader, CrewLineup } from "@/components/Crew";
import { api, EXPLORER_TX, fmtPct, fmtUnits, fmtUsd, short, type AgentStatus, type Battle, type Leaderboard, type Me, type Portfolio, type Proposal, type Trade, type CrewDetail, type Economy } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";

type Tab = "feed" | "trades" | "risk";

const hbar = (tinybar: string) => (Number(tinybar) / 1e8).toFixed(4);

function CrewPanel({ crew, p, agents, side, econ }: { crew: CrewDetail; p: Portfolio | null; agents: AgentStatus[]; side: Side; econ: Economy | null }) {
  const ret = p?.net_return_pct ?? 0;
  const statuses = Object.fromEntries(agents.map((a) => [a.role, a.last_event?.type ?? a.status])) as Partial<Record<Role, string>>;
  return (
    <section className="panel-manga p-4" data-testid={`crew-${side === "A" ? "L" : "R"}`} aria-label={`Crew ${side}: ${crew.name}`}>
      <CrewHeader side={side} name={crew.name} captain={crew.captain.ens_name ?? crew.captain.display_name ?? short(crew.captain.wallet_address)} />
      {/* Trading layer: plain, precise numbers. */}
      <div className="terminal mt-3 p-3">
        <div className="text-xs uppercase tracking-wider text-slate">Portfolio value</div>
        <div className="num text-3xl">{fmtUsd(p?.nav)}</div>
        <div className={`num text-lg ${ret >= 0 ? "text-up-dark" : "text-down-dark"}`}>{fmtPct(ret)} <span className="text-xs text-slate">net return</span></div>
        {p?.halted && <div className="mt-1 border border-crimson px-1 text-xs uppercase text-crimson">halted: fail closed</div>}
      </div>
      <div className="mt-3"><CrewLineup side={side} statuses={statuses} compact /></div>
      {/* Agent economy on Hedera: kept apart from trading NAV, which is the only thing that ranks crews. */}
      <div className="terminal mt-3 p-3 text-sm" aria-label="Agent economy on Hedera">
        <div className="text-xs uppercase tracking-wider text-slate">Agent economy · Hedera testnet</div>
        {econ && econ.entries.length ? (<>
          <div className="num">{hbar(econ.net_tinybar)} HBAR net <span className="text-xs text-slate">({hbar(econ.revenue_tinybar)} in, {hbar(econ.cost_tinybar)} out)</span></div>
          {econ.entries.slice(-3).reverse().map((e, i) => (
            <div key={i} className="num text-xs text-slate">{e.agent} {e.direction === "REVENUE" ? "+" : "-"}{hbar(e.amount_tinybar)} · {e.purpose}
              {e.hashscan_url && <> · <a className="underline" href={e.hashscan_url} target="_blank" rel="noreferrer">HashScan</a></>}</div>))}
        </>) : <div className="text-xs text-slate">No agent payments yet.</div>}
      </div>
    </section>
  );
}

export default function Arena() {
  const { id } = useParams<{ id: string }>();
  const auth = useAuth();
  const battle = usePoll(() => api<Battle>(`/battles/${id}`), 2000, [id]);
  const b = battle.data;
  const crews = b?.crew_details ?? [];
  const board = usePoll(() => api<Leaderboard>(`/battles/${id}/leaderboard`), 2000, [id]);
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated]);
  const live = b && b.status !== "CREATED" && b.status !== "CREWS_REGISTERED";
  const key = crews.map((c) => c.id).join(",");
  const portfolios = usePoll(async () => (live ? Promise.all(crews.map((c) => api<Portfolio>(`/crews/${c.id}/portfolio`).catch(() => null))) : []), 2000, [key, live]);
  const agents = usePoll(async () => Promise.all(crews.map((c) => api<AgentStatus[]>(`/crews/${c.id}/agents`).catch(() => [] as AgentStatus[]))), 2000, [key]);
  const history = usePoll(async () => Promise.all(crews.map((c) => api<{ trades: Trade[]; proposals: Proposal[] }>(`/crews/${c.id}/trades`).catch(() => ({ trades: [], proposals: [] })))), 2000, [key]);
  const econ = usePoll(async () => Promise.all(crews.map((c) => api<Economy>(`/crews/${c.id}/economy`).catch(() => null))), 10000, [key]);
  const [tab, setTab] = useState<Tab>("feed");
  const [err, setErr] = useState<string | null>(null);
  const [auto, setAuto] = useState(false);
  const busy = useRef(false);

  // Round control is creator-only on the server too; hiding the buttons here is only a convenience.
  const isCreator = !!(b && me.data && me.data.id === b.creator_id);
  async function act(path: string) {
    if (busy.current) return;
    busy.current = true; setErr(null);
    try { await api(`/battles/${id}/${path}`, { method: "POST", headers: await auth.headers() }); await battle.refresh(); await board.refresh(); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); setAuto(false); }
    finally { busy.current = false; }
  }
  useEffect(() => {
    if (!auto || b?.status !== "ACTIVE") return;
    const t = setInterval(() => void act("rounds"), 3000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auto, b?.status]);

  if (battle.error && !b) return <p className="p-10 text-crimson">{battle.error}</p>;
  if (!b) return <p className="p-10">Loading…</p>;

  const P = portfolios.data ?? [];
  const A = agents.data ?? [];
  const H = history.data ?? [];
  const names = crews.map((c) => c.name);
  const remaining = b.end_time ? Math.max(0, Math.floor((new Date(b.end_time).getTime() - new Date(b.server_time).getTime()) / 1000)) : b.rules.duration_seconds;
  const events = crews.flatMap((c, i) => (H[i]?.proposals ?? []).map((p) => ({ crew: c.name, ...p }))).sort((a, z) => z.round - a.round);
  const trades = crews.flatMap((c, i) => (H[i]?.trades ?? []).map((t) => ({ crew: c.name, ...t }))).sort((a, z) => z.round - a.round);
  const risk = events.filter((e) => e.decision?.decision === "REJECT" || e.rejection_reason);

  return (
    <div className="arena-dark min-h-screen"><div className="mx-auto max-w-7xl px-4 py-4">
      {b.mode === "mock" && (
        <div className="mb-3 border-2 border-crimson bg-paper px-3 py-2 text-center text-sm uppercase tracking-widest text-crimson" role="status">
          Mock execution: simulated market and fills. No funds, no on-chain trades.
        </div>
      )}
      <div className="mb-3 flex flex-wrap items-center gap-4">
        <h1 className="headline text-5xl">Battle #{b.id}</h1>
        <span className={b.status === "ACTIVE" ? "stamp" : "num border-2 border-ink px-2 text-sm"}>{b.status}</span>
        <span className="num text-sm text-slate">round {b.round} · {b.pool_id}</span>
        {b.status === "ACTIVE" && <span className="num ml-auto border-2 border-ink bg-ink px-3 py-1 text-xl text-paper" aria-label="Time left">
          {Math.floor(remaining / 60)}:{String(remaining % 60).padStart(2, "0")}</span>}
        {b.status === "COMPLETED" && <Link className="btn btn-primary !py-1 text-sm" href={`/bounty/${b.id}`}>View bounty poster</Link>}
      </div>
      {isCreator && (
        <div className="mb-3 flex flex-wrap items-center gap-2 border-2 border-ink bg-paper p-2 text-sm">
          <span className="uppercase tracking-wider text-slate">Creator controls</span>
          <button className="btn btn-ghost !py-1" disabled={b.status !== "CREWS_REGISTERED"} onClick={() => act("start")}>Start</button>
          <button className="btn btn-ghost !py-1" disabled={b.status !== "ACTIVE"} onClick={() => act("rounds")}>Run round</button>
          <button className="btn btn-ghost !py-1" disabled={b.status !== "ACTIVE"} aria-pressed={auto} onClick={() => setAuto(!auto)}>{auto ? "Stop auto" : "Auto-run"}</button>
          <button className="btn btn-ghost !py-1" disabled={b.status !== "ACTIVE"} onClick={() => act("end")}>End</button>
          <button className="btn btn-primary !py-1" disabled={b.status !== "SETTLING"} onClick={() => act("settle")}>Settle</button>
        </div>
      )}
      {err && <p className="mb-3 border-2 border-crimson bg-paper p-2 text-crimson" role="alert">{err}</p>}
      {crews.length < 2 && <p className="mb-3">Waiting for {2 - crews.length} more crew(s). <Link className="underline" href="/lobby">Back to lobby</Link></p>}

      <div className="grid gap-4 xl:grid-cols-[320px_1fr_320px]">
        {crews[0] ? <CrewPanel crew={crews[0]} p={P[0] ?? null} agents={A[0] ?? []} side="A" econ={econ.data?.[0] ?? null} /> : <div />}
        <div className="terminal h-fit p-4">
          <div className="mb-2 text-xs uppercase tracking-wider text-slate">Net return by round</div>
          <NavChart series={P.filter((x): x is Portfolio => !!x)} labels={names} />
          {board.data?.winner && <p className="mt-3 text-center"><span className="stamp text-2xl">Winner: {crews.find((c) => c.id === board.data!.winner)?.name}</span></p>}
        </div>
        {crews[1] ? <CrewPanel crew={crews[1]} p={P[1] ?? null} agents={A[1] ?? []} side="B" econ={econ.data?.[1] ?? null} /> : <div />}
      </div>

      <div className="terminal mt-4">
        <div role="tablist" aria-label="Battle activity" className="flex border-b-2 border-ink">
          {([["feed", "Agent feed"], ["trades", "Trade history"], ["risk", `Risk events (${risk.length})`]] as const).map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
              className={`px-4 py-2 font-display text-lg tracking-wider ${tab === k ? "bg-ink text-paper" : "hover:bg-parchment"}`}>{l}</button>))}
        </div>
        <div className="num max-h-96 overflow-auto p-3 text-sm">
          {tab === "feed" && (events.length === 0 ? <p className="text-slate">No agent activity yet.</p> : events.map((e, i) => (
            <div key={i} className="border-b border-ink/10 py-2">
              <span className="text-slate">R{e.round}</span> <b>{e.crew}</b>
              {e.signal && <> · Navigator: {e.signal.signal} ({Math.round(e.signal.confidence * 100)}%)</>}
              {e.proposal && <> · Trader: {fmtUnits(e.proposal.amount_in)} {e.proposal.token_in} → {e.proposal.token_out}</>}
              {e.decision && <> · Riskmaster: <span className={e.decision.decision === "APPROVE" ? "" : "text-crimson"}>{e.decision.decision}</span></>}
              {e.signal?.reasoning && <div className="font-body italic text-muted-ink">“{e.signal.reasoning}”</div>}
              {e.rejection_reason && <div className="font-body text-crimson">{e.rejection_reason}</div>}
            </div>)))}
          {tab === "trades" && (trades.length === 0 ? <p className="text-slate">No fills yet.</p> : (
            <table className="w-full text-left"><thead className="text-xs uppercase text-slate"><tr><th>R</th><th>Crew</th><th>Swap</th><th>Gas</th><th>Tx</th></tr></thead>
              <tbody>{trades.map((t, i) => (
                <tr key={i} className="border-t border-ink/10"><td>{t.round}</td><td>{t.crew}</td>
                  <td>{fmtUnits(t.amount_in)} {t.token_in} → {fmtUnits(t.amount_out, 4)} {t.token_out}</td><td>{fmtUnits(t.gas_cost, 4)}</td>
                  <td>{b.mode === "mock" ? <span className="text-slate" title="Mock fill, no chain transaction">{short(t.tx_hash, 4)} (mock)</span> : <a className="underline" href={`${EXPLORER_TX}${t.tx_hash}`} target="_blank" rel="noreferrer">{short(t.tx_hash, 4)}</a>}</td></tr>))}</tbody></table>))}
          {tab === "risk" && (risk.length === 0 ? <p className="text-slate">No rejections.</p> : risk.map((e, i) => (
            <div key={i} className="border-b border-ink/10 py-2"><span className="text-slate">R{e.round}</span> <b>{e.crew}</b> <span className="text-crimson">{e.rejection_reason ?? e.decision?.reason}</span></div>)))}
        </div>
      </div>
    </div></div>
  );
}
