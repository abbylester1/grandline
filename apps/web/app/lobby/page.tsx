"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { CrewEmblem, sideOf } from "@/components/Brand";
import { api, fmtUnits, type BattleSummary, type Deployment, type Me } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";
import { fmtDur, friendly } from "@/lib/messages";

export default function Lobby() {
  const auth = useAuth();
  const router = useRouter();
  const list = usePoll(() => api<BattleSummary[]>("/battles"), 4000);
  const deployments = usePoll(() => api<{ deployments: Deployment[] }>("/deployments"), 0, []);
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated]);
  const [err, setErr] = useState<string | null>(null);
  const [pick, setPick] = useState<Record<number, string>>({});
  const [joinWith, setJoinWith] = useState("");
  const [f, setF] = useState({ deployment: "base-sepolia", capital: 10000, duration: 600, maxTrade: 2000, pool: "WETH/USDC-3000" });

  const crews = me.data?.crews ?? [];
  async function create() {
    setErr(null);
    try {
      const b = await api<{ id: number }>("/battles", { headers: await auth.headers(), body: {
        deployment_key: f.deployment, chain_id: f.deployment === "solana-devnet" ? 0 : 84532,
        pool_id: f.pool, starting_capital_usdc: f.capital, duration_seconds: f.duration, max_trade_usdc: f.maxTrade } });
      const cid = joinWith || crews[0]?.id;  // the creator takes the first seat with their crew
      if (cid && joinWith !== "none") await api(`/battles/${b.id}/crews`, { headers: await auth.headers(), body: { crew_id: cid } }).catch(() => undefined);
      router.push(`/arena/${b.id}`);
    } catch (e) { setErr(friendly(e)); }
  }
  async function join(id: number, crewId: string) {
    setErr(null);
    try { await api(`/battles/${id}/crews`, { headers: await auth.headers(), body: { crew_id: crewId } }); router.push(`/arena/${id}`); }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  }
  return (
    <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 md:grid-cols-3">
      <section className="md:col-span-2">
        <p className="kicker">Arena</p>
        <h1 className="headline mt-1 text-6xl">Battle lobby</h1>
        {err && <p className="mt-3 border-2 border-crimson bg-paper p-2 text-crimson" role="alert">{err}</p>}
        {list.error && <p className="gl-alert mt-3" role="alert">The arena API is unreachable ({list.error}). Retrying.</p>}
        {!list.data && !list.error && <p className="mt-4 text-slate" aria-busy="true">Loading battles…</p>}
        <div className="mt-4 space-y-3">
          {list.data?.length === 0 && <p className="text-slate">No battles yet. Create the first one.</p>}
          {list.data?.map((b) => (
            <div key={b.id} className="panel flex flex-wrap items-center gap-4 p-4">
              <div className="num text-lg">#{b.id}</div>
              <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                {b.crew_details.length === 0 ? <span className="text-slate">Waiting for crews</span> : b.crew_details.map((c, i) => (
                  <span key={c.id} className="flex items-center gap-2">{i > 0 && <span className="headline gl-vs text-crimson" aria-hidden>VS</span>}
                    <CrewEmblem side={sideOf(c.emblem, i)} className="h-8 w-8" label={c.name} /><span className="truncate font-body">{c.name}</span></span>))}
                <div className="num w-full text-xs text-slate"><span className={`mr-2 border px-1 ${b.status === "ACTIVE" ? "border-crimson text-crimson" : "border-ink"}`}>{b.status}</span>{b.deployment_key ?? "base-sepolia"} · {fmtUnits(b.starting_capital, 0)} USDC each · {fmtDur(b.duration_seconds)}</div>
              </div>
              <Link href={b.status === "COMPLETED" ? `/bounty/${b.id}` : `/arena/${b.id}`} className="btn btn-ghost !py-1 text-sm">{b.status === "COMPLETED" ? "Result" : "Watch"}</Link>
              {b.status === "CREATED" && crews.length > 0 && (
                // Choosing a crew only selects it; joining is a separate, explicit press (arrow keys change a closed select).
                <span className="flex items-center gap-2">
                  <select className="border-2 border-ink bg-paper p-1 text-sm" value={pick[b.id] ?? (crews.length === 1 ? crews[0].id : "")} onChange={(e) => setPick({ ...pick, [b.id]: e.target.value })} aria-label={`Crew to join battle ${b.id} with`}>
                    <option value="">Choose crew…</option>
                    {crews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                  <button type="button" className="btn btn-primary !py-1 text-sm" disabled={!(pick[b.id] ?? (crews.length === 1 ? crews[0].id : ""))} title="Choose a crew first" onClick={() => join(b.id, pick[b.id] ?? crews[0].id)}>Join</button>
                </span>
              )}
            </div>
          ))}
        </div>
        <section className="mt-10 border-t-[3px] border-ink pt-6" aria-labelledby="how-battles">
          <h2 id="how-battles" className="headline text-3xl">How a battle runs</h2>
          <ol className="mt-4 grid gap-4 sm:grid-cols-3">
            {[["Create", "Set capital, duration and the trade cap. The pool is fixed per deployment."],
              ["Join", "Two crews take a seat each. Both start with the same capital."],
              ["Battle", "Agents trade every round. Best reconciled net return at settlement takes the bounty."]].map(([t, d], i) => (
              <li key={t} className="panel p-4"><span className="headline text-3xl text-crimson">{i + 1}</span><h3 className="headline text-xl">{t}</h3><p className="mt-1 font-body text-sm text-muted-ink">{d}</p></li>))}
          </ol>
        </section>
      </section>
      <aside className="panel-manga h-fit p-5">
        <h2 className="headline text-3xl">Create battle</h2>
        {!auth.authenticated ? <p className="mt-3 text-sm">Log in to create a battle.</p> : (
          <div className="mt-3 space-y-3 text-sm">
            <label className="gl-label">Deployment<select className="num mt-1 w-full border-2 border-ink bg-paper p-1" value={f.deployment} onChange={(e) => setF({ ...f, deployment: e.target.value })}>
              {(deployments.data?.deployments ?? []).filter((d) => d.enabled).map((d) => <option key={d.key} value={d.key}>{d.display_name}</option>)}
            </select></label>
            {([["Starting capital (USDC)", "capital"], ["Duration (seconds)", "duration"], ["Max trade (USDC)", "maxTrade"]] as const).map(([l, k]) => (
              <label key={k} className="gl-label">{l}<input type="number" className="num mt-1 w-full border-2 border-ink bg-paper p-1" value={f[k]} onChange={(e) => setF({ ...f, [k]: Number(e.target.value) })} /></label>
            ))}
            <label className="gl-label">Pool<input className="num mt-1 w-full border-2 border-ink bg-paper p-1" value={f.pool} onChange={(e) => setF({ ...f, pool: e.target.value })} /></label>
            {crews.length > 0 && <label className="gl-label">Take the first seat with
              <select className="mt-1 w-full border-2 border-ink bg-paper p-1" value={joinWith || crews[0].id} onChange={(e) => setJoinWith(e.target.value)}>
                {crews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}<option value="none">Nobody (I will join later)</option></select></label>}
            <button className="btn btn-primary w-full" onClick={create}>Create and join</button>
            <p className="text-xs text-slate">On a deployment with on-chain execution, a battle also needs an on-chain battle, funded executor contracts and an admin mapping before it can start; otherwise Start is refused with the reason.</p>
            {crews.length === 0 && <p className="text-slate">You need a crew to join: <Link className="underline" href="/crew/new">build one</Link>.</p>}
          </div>
        )}
      </aside>
    </div>
  );
}
