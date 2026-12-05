"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, fmtUnits, type BattleSummary, type Me } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";

export default function Lobby() {
  const auth = useAuth();
  const router = useRouter();
  const list = usePoll(() => api<BattleSummary[]>("/battles"), 4000);
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated]);
  const [err, setErr] = useState<string | null>(null);
  const [f, setF] = useState({ capital: 10000, duration: 600, maxTrade: 2000, pool: "WETH/USDC-3000" });

  async function create() {
    setErr(null);
    try {
      const b = await api<{ id: number }>("/battles", { headers: await auth.headers(), body: {
        pool_id: f.pool, starting_capital_usdc: f.capital, duration_seconds: f.duration, max_trade_usdc: f.maxTrade } });
      router.push(`/arena/${b.id}`);
    } catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  }
  async function join(id: number, crewId: string) {
    setErr(null);
    try { await api(`/battles/${id}/crews`, { headers: await auth.headers(), body: { crew_id: crewId } }); router.push(`/arena/${id}`); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  }
  const crews = me.data?.crews ?? [];

  return (
    <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 md:grid-cols-3">
      <section className="md:col-span-2">
        <p className="kicker">Arena</p>
        <h1 className="headline mt-1 text-6xl">Battle lobby</h1>
        {err && <p className="mt-3 border-2 border-crimson bg-paper p-2 text-crimson" role="alert">{err}</p>}
        {list.error && <p className="mt-3 text-crimson">API unreachable: {list.error}</p>}
        <div className="mt-4 space-y-3">
          {list.data?.length === 0 && <p className="text-slate">No battles yet. Create the first one.</p>}
          {list.data?.map((b) => (
            <div key={b.id} className="panel flex flex-wrap items-center gap-4 p-4">
              <div className="num text-lg">#{b.id}</div>
              <div className="flex-1">
                <div>{b.crew_details.map((c) => c.name).join("  vs  ") || "Waiting for crews"}</div>
                <div className="num text-xs text-slate">{b.status} · {fmtUnits(b.starting_capital, 0)} USDC each · {Math.round(b.duration_seconds / 60)} min</div>
              </div>
              <Link href={b.status === "COMPLETED" ? `/bounty/${b.id}` : `/arena/${b.id}`} className="btn btn-ghost !py-1 text-sm">{b.status === "COMPLETED" ? "Result" : "Watch"}</Link>
              {b.status === "CREATED" && crews.length > 0 && (
                <select className="border-2 border-ink bg-paper p-1 text-sm" defaultValue="" onChange={(e) => e.target.value && join(b.id, e.target.value)} aria-label={`Join battle ${b.id}`}>
                  <option value="">Join with…</option>
                  {crews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              )}
            </div>
          ))}
        </div>
      </section>
      <aside className="panel-manga h-fit p-5">
        <h2 className="headline text-3xl">Create battle</h2>
        {!auth.authenticated ? <p className="mt-3 text-sm">Log in to create a battle.</p> : (
          <div className="mt-3 space-y-3 text-sm">
            {([["Starting capital (USDC)", "capital"], ["Duration (seconds)", "duration"], ["Max trade (USDC)", "maxTrade"]] as const).map(([l, k]) => (
              <label key={k} className="block">{l}<input type="number" className="num mt-1 w-full border-2 border-ink bg-paper p-1" value={f[k]} onChange={(e) => setF({ ...f, [k]: Number(e.target.value) })} /></label>
            ))}
            <label className="block">Pool<input className="num mt-1 w-full border-2 border-ink bg-paper p-1" value={f.pool} onChange={(e) => setF({ ...f, pool: e.target.value })} /></label>
            <button className="btn btn-primary w-full" onClick={create}>Create</button>
            {crews.length === 0 && <p className="text-slate">You need a crew to join: <Link className="underline" href="/crew/new">build one</Link>.</p>}
          </div>
        )}
      </aside>
    </div>
  );
}
