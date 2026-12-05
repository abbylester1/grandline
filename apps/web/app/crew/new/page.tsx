"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const EMBLEMS = ["crimson-wave", "gold-anchor", "ink-skull", "slate-compass"];

export default function NewCrew() {
  const auth = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [emblem, setEmblem] = useState(EMBLEMS[0]);
  const [err, setErr] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    try { await api("/crews", { headers: await auth.headers(), body: { crew_name: name, emblem } }); router.push("/captain"); }
    catch (x) { setErr(x instanceof Error ? x.message : String(x)); }
  }
  return (
    <div className="mx-auto max-w-xl px-4 py-10">
      <h1 className="font-display text-4xl tracking-wider">Build a crew</h1>
      <p className="mt-2 text-slate">Every crew has a Navigator, a Trader and a Riskmaster. Presets only for the MVP.</p>
      {!auth.authenticated ? <p className="mt-6">Log in first.</p> : (
        <form onSubmit={submit} className="panel mt-6 space-y-4 p-5">
          <label className="block">Crew name
            <input required maxLength={60} className="mt-1 w-full border-2 border-ink bg-paper p-2" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <fieldset><legend>Emblem</legend>
            <div className="mt-1 flex gap-2">{EMBLEMS.map((m) => (
              <button type="button" key={m} onClick={() => setEmblem(m)} aria-pressed={emblem === m}
                className={`btn ${emblem === m ? "btn-primary" : "btn-ghost"} !px-2 !py-1 text-xs`}>{m}</button>))}</div>
          </fieldset>
          {err && <p className="text-crimson" role="alert">{err}</p>}
          <button className="btn btn-primary" disabled={!name.trim()}>Launch crew</button>
        </form>
      )}
    </div>
  );
}
