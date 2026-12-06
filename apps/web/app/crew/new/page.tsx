"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { CrewEmblem, type Side } from "@/components/Brand";
import { CrewLineup } from "@/components/Crew";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { usePoll } from "@/lib/hooks";
import { LoginHint } from "@/components/States";

const EMBLEMS: { side: Side; value: string; label: string }[] = [
  { side: "A", value: "crew-a", label: "Red Tide" },
  { side: "B", value: "crew-b", label: "Blue Horizon" },
];

export default function NewCrew() {
  const auth = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [emblem, setEmblem] = useState(EMBLEMS[0]);
  const strategies = usePoll(() => api<{ key: string; label: string; blurb: string }[]>("/strategies"), 0, []);
  const [strategy, setStrategy] = useState("momentum");
  const [err, setErr] = useState<string | null>(null);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setErr(null);
    try { await api("/crews", { headers: await auth.headers(), body: { crew_name: name.trim(), emblem: emblem.value, strategy } }); router.push("/captain"); }
    catch (x) { setErr(x instanceof Error ? x.message : String(x)); }
  }
  return (
    <div className="mx-auto max-w-7xl px-4 py-10">
      <p className="kicker">Crew creation</p>
      <h1 className="headline mt-1 text-6xl">Raise your colours</h1>
      <p className="mt-2 font-body text-muted-ink">Every crew sails with a Navigator, a Trader and a Riskmaster. Pick a strategy preset: your agents trade by its rules, no API key needed.</p>
      {!auth.authenticated ? <><button className="btn btn-primary mt-6" onClick={() => auth.login()}>Log in to build a crew</button><LoginHint /></> : (
        <form onSubmit={submit} className="mt-6 grid gap-8 lg:grid-cols-[340px_1fr]">
          <div className="panel-manga h-fit space-y-5 p-5">
            <label className="block font-display text-xl tracking-wider">Crew name
              <input required maxLength={60} className="field mt-1 font-ui text-base" value={name} onChange={(e) => setName(e.target.value)} />
            </label>
            <fieldset>
              <legend className="font-display text-xl tracking-wider">Crew emblem</legend>
              <div className="mt-2 grid grid-cols-2 gap-3">
                {EMBLEMS.map((m) => (
                  <label key={m.value} className={`cursor-pointer border-2 p-2 text-center text-sm ${emblem.value === m.value ? "border-crimson bg-parchment" : "border-ink"}`}>
                    <input type="radio" name="emblem" className="sr-only" checked={emblem.value === m.value} onChange={() => setEmblem(m)} />
                    <CrewEmblem side={m.side} className="mx-auto w-24" label={m.label} />
                    <span className="mt-1 block">{m.label}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <fieldset>
              <legend className="font-display text-xl tracking-wider">Strategy preset</legend>
              <div className="mt-2 space-y-2">
                {strategies.data?.map((p) => (
                  <label key={p.key} className={`block cursor-pointer border-2 p-2 text-sm ${strategy === p.key ? "border-crimson bg-parchment" : "border-ink"}`}>
                    <input type="radio" name="strategy" className="sr-only" checked={strategy === p.key} onChange={() => setStrategy(p.key)} />
                    <span className="font-display text-lg tracking-wider">{p.label}</span>
                    <span className="block font-body text-muted-ink">{p.blurb}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            {err && <p className="text-crimson" role="alert">{err}</p>}
            <button className="btn btn-primary w-full text-xl" disabled={!name.trim()}>Launch crew</button>
          </div>
          <div>
            <h2 className="headline text-3xl">{name.trim() || "Your crew"}</h2>
            <div className="mt-3"><CrewLineup side={emblem.side} /></div>
          </div>
        </form>
      )}
    </div>
  );
}
