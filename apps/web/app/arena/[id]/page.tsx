"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { NavChart } from "@/components/NavChart";
import { api, EXPLORER_TX, fmtPct, fmtUnits, fmtUsd, short, type AgentStatus, type Battle, type Leaderboard, type Me, type Portfolio, type Proposal, type Trade, type CrewDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";

type Tab = "feed" | "trades" | "risk";

function CrewPanel({ crew, p, agents, side }: { crew: CrewDetail; p: Portfolio | null; agents: AgentStatus[]; side: "L" | "R" }) {
  const ret = p?.net_return_pct ?? 0;
  return (
    <div className="panel p-4" data-testid={`crew-${side}`}>
      <div className="font-display text-2xl tracking-wider">{crew.name}</div>
      <div className="text-xs text-slate">Captain {crew.captain.ens_name ?? crew.captain.display_name ?? short(crew.captain.wallet_address)}</div>
      <div className="mt-3 num text-3xl">{fmtUsd(p?.nav)}</div>
      <div className={`num text-lg ${ret >= 0 ? "text-ink" : "text-crimson"}`}>{fmtPct(ret)}</div>
      {p?.halted && <div className="mt-1 border border-crimson px-1 text-xs uppercase text-crimson">halted: fail closed</div>}
      <ul className="mt-3 space-y-1 text-sm">
        {agents.map((a) => (
          <li key={a.role} className="flex justify-between border-t border-ink/20 pt-1">
            <span className="capitalize">{a.role}</span>
            <span className="num text-xs text-slate">{a.last_event?.type ?? a.status}</span>
          </li>))}
      </ul>
    </div>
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
    <div className="mx-auto max-w-7xl px-4 py-4">
      {b.mode === "mock" && (
        <div className="mb-3 border-2 border-crimson bg-paper px-3 py-2 text-center text-sm uppercase tracking-widest text-crimson" role="status">
          Mock execution: simulated market and fills. No funds, no on-chain trades.
        </div>
      )}
      <div className="mb-3 flex flex-wrap items-center gap-4">
        <h1 className="font-display text-3xl tracking-wider">Battle #{b.id}</h1>
        <span className="num border-2 border-ink px-2 text-sm">{b.status}</span>
        <span className="num text-sm text-slate">round {b.round} · {b.status === "ACTIVE" ? `${Math.floor(remaining / 60)}:${String(remaining % 60).padStart(2, "0")} left` : b.pool_id}</span>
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

      <div className="grid gap-4 lg:grid-cols-[260px_1fr_260px]">
        {crews[0] ? <CrewPanel crew={crews[0]} p={P[0] ?? null} agents={A[0] ?? []} side="L" /> : <div />}
        <div className="panel p-4">
          <NavChart series={P.filter((x): x is Portfolio => !!x)} labels={names} />
          {board.data?.winner && <p className="mt-2 text-center font-display text-xl tracking-wider text-crimson">Winner: {crews.find((c) => c.id === board.data!.winner)?.name}</p>}
        </div>
        {crews[1] ? <CrewPanel crew={crews[1]} p={P[1] ?? null} agents={A[1] ?? []} side="R" /> : <div />}
      </div>

      <div className="panel mt-4">
        <div role="tablist" className="flex border-b-2 border-ink">
          {([["feed", "Agent feed"], ["trades", "Trade history"], ["risk", `Risk events (${risk.length})`]] as const).map(([k, l]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
              className={`px-4 py-2 text-sm uppercase tracking-wider ${tab === k ? "bg-ink text-paper" : "hover:bg-parchment"}`}>{l}</button>))}
        </div>
        <div className="num max-h-96 overflow-auto p-3 text-sm">
          {tab === "feed" && (events.length === 0 ? <p className="text-slate">No agent activity yet.</p> : events.map((e, i) => (
            <div key={i} className="border-b border-ink/10 py-2">
              <span className="text-slate">R{e.round}</span> <b>{e.crew}</b>
              {e.signal && <> · Navigator: {e.signal.signal} ({Math.round(e.signal.confidence * 100)}%)</>}
              {e.proposal && <> · Trader: {fmtUnits(e.proposal.amount_in)} {e.proposal.token_in} → {e.proposal.token_out}</>}
              {e.decision && <> · Riskmaster: <span className={e.decision.decision === "APPROVE" ? "" : "text-crimson"}>{e.decision.decision}</span></>}
              {e.signal?.reasoning && <div className="font-body text-slate">{e.signal.reasoning}</div>}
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
    </div>
  );
}
