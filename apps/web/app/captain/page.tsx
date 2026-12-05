"use client";
import Link from "next/link";
import { useState } from "react";
import { CaptainArt } from "@/components/Captain";
import { api, short, type Me } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";

type Profile = { record: { battles: number; wins: number; best_net_return_pct: number | null } };

export default function CaptainPage() {
  const auth = useAuth();
  const me = usePoll(async () => (auth.authenticated ? api<Me>("/me", { headers: await auth.headers() }) : null), 0, [auth.authenticated]);
  const prof = usePoll(async () => (me.data ? api<Profile>(`/captains/${me.data.id}`) : null), 0, [me.data?.id]);
  const [ens, setEns] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  async function link() {
    setMsg(null);
    try { await api("/captains/me/ens", { headers: await auth.headers(), body: { ens_name: ens } }); setMsg("Linked."); await me.refresh(); }
    catch (e) { setMsg(e instanceof Error ? e.message : String(e)); }
  }
  if (!auth.authenticated) return <p className="mx-auto max-w-3xl px-4 py-10">Log in to see your captain profile.</p>;
  const m = me.data;
  return (
    <div className="mx-auto grid max-w-5xl gap-8 px-4 py-10 md:grid-cols-[220px_1fr]">
      <div className="panel p-3"><CaptainArt className="w-full" /></div>
      <div>
        <h1 className="font-display text-4xl tracking-wider">{m?.ens_name ?? m?.display_name ?? "Captain"}</h1>
        <p className="num text-sm text-slate">{short(m?.wallet_address)}</p>
        <div className="mt-4 grid grid-cols-3 gap-3 text-center">
          {[["Battles", prof.data?.record.battles], ["Wins", prof.data?.record.wins], ["Best return", prof.data?.record.best_net_return_pct == null ? "-" : `${prof.data.record.best_net_return_pct.toFixed(2)}%`]].map(([l, v]) => (
            <div key={String(l)} className="panel p-3"><div className="num text-2xl">{v ?? "-"}</div><div className="text-xs uppercase tracking-wider text-slate">{l}</div></div>))}
        </div>
        <h2 className="mt-8 font-display text-2xl tracking-wider">Crews</h2>
        <ul className="mt-2 space-y-2">{m?.crews.map((c) => <li key={c.id} className="panel p-3">{c.name} <span className="text-xs text-slate">· {c.emblem}</span></li>)}</ul>
        {m?.crews.length === 0 && <p className="text-slate">None yet. <Link className="underline" href="/crew/new">Build one</Link>.</p>}
        <h2 className="mt-8 font-display text-2xl tracking-wider">ENS identity</h2>
        <p className="text-sm text-slate">The name must resolve to your wallet. Claims are verified live; they are never trusted.</p>
        <div className="mt-2 flex gap-2">
          <input className="num flex-1 border-2 border-ink bg-paper p-2" placeholder="name.eth" value={ens} onChange={(e) => setEns(e.target.value)} />
          <button className="btn btn-primary" onClick={link} disabled={!ens}>Link</button>
        </div>
        {msg && <p className="mt-2 text-sm">{msg}</p>}
      </div>
    </div>
  );
}
