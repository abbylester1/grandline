"use client";
import { useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { short, type BattleEvent, type CrewDetail } from "@/lib/api";
import { EVENT_LABEL, EVIDENCE_LABEL, type ActionView } from "@/lib/battle";

export function Timeline({ events, crews, onInspect, actions }: {
  events: BattleEvent[]; crews: CrewDetail[]; actions: ActionView[]; onInspect: (a: ActionView) => void;
}) {
  // Filters live in the URL so a filtered view survives reload and can be shared.
  const params = useSearchParams(), router = useRouter(), path = usePathname();
  const crew = params.get("crew") ?? "all", cls = params.get("evidence") ?? "all";
  const set = (k: string, v: string) => {
    const q = new URLSearchParams(params.toString());
    if (v === "all") q.delete(k); else q.set(k, v);
    router.replace(q.size ? `${path}?${q}` : path, { scroll: false });
  };
  const name = (id: string | null) => (id ? crews.find((c) => c.id === id)?.name ?? short(id) : "Battle");
  const shown = events.filter((e) => (crew === "all" || e.crew_id === crew) && (cls === "all" || e.evidence_class === cls)).slice().reverse();
  const [all, setAll] = useState(false);
  const byAction = new Map(actions.map((a) => [a.actionId, a]));
  // Fold runs of identical rows (same crew, type and text: e.g. 26 holds in a row) so real actions stay visible.
  const rows: { e: BattleEvent; n: number; first: BattleEvent }[] = [];
  for (const e of shown) {
    const last = rows.at(-1);
    if (last && !byAction.get(e.action_id)?.tx && last.e.crew_id === e.crew_id && last.e.type === e.type && last.e.summary === e.summary) { last.n++; last.first = e; }
    else rows.push({ e, n: 1, first: e });
  }
  return (
    <div>
      <div className="flex flex-wrap gap-3 p-3 text-sm">
        <label>Crew <select className="gl-select" value={crew} onChange={(e) => set("crew", e.target.value)}>
          <option value="all">All</option>{crews.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label>Evidence <select className="gl-select" value={cls} onChange={(e) => set("evidence", e.target.value)}>
          <option value="all">All</option>{Object.entries(EVIDENCE_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        <span className="num ml-auto self-center text-xs text-line">{shown.length} events</span>
      </div>
      {shown.length === 0 ? <p className="p-3 text-line">No events yet.</p> : (
        <ol className="gl-timeline">
          {(all ? rows : rows.slice(0, 8)).map(({ e, n, first }) => {
            const a = byAction.get(e.action_id);
            return (
              <li key={e.event_id} className={`gl-timeline__row${n > 1 ? " is-run" : ""}${a?.tx ? " has-tx" : ""}`} data-evidence={e.evidence_class}>
                <time className="num text-xs text-line" dateTime={e.occurred_at}>{new Date(e.occurred_at).toLocaleTimeString()}
                  {e.round != null && (n > 1 ? ` · R${first.round}–R${e.round}` : ` · R${e.round}`)}</time>
                <span className="gl-evidence">{EVIDENCE_LABEL[e.evidence_class]}</span>
                <span className="min-w-0"><b>{name(e.crew_id)}</b> · {EVENT_LABEL[e.type] ?? e.type}{n > 1 && <span className="gl-badge ml-2">×{n}</span>}<span className="block text-sm text-line">{e.summary}</span></span>
                {a && (a.tx || e.type === "trade_proposed") ? <button type="button" className="gl-link text-sm" onClick={() => onInspect(a)}>Details</button> : <span />}
              </li>);
          })}
        </ol>)}
      {rows.length > 8 && <button type="button" className="gl-link p-3 text-sm" onClick={() => setAll(!all)}>{all ? "Show latest only" : `Show all ${rows.length} rows`}</button>}
    </div>
  );
}
