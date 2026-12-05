"use client";
import { short, type CrewDetail, type TxList } from "@/lib/api";
import { type ActionView } from "@/lib/battle";
import { StatusBadge } from "./shared";

export function TxHistory({ txs, crews, actions, onInspect }: { txs: TxList | null; crews: CrewDetail[]; actions: ActionView[]; onInspect: (a: ActionView) => void }) {
  const list = txs?.transactions ?? [];
  if (!txs) return <p className="p-3 text-line">Loading transactions…</p>;
  if (!list.length) return <p className="p-3 text-line">No execution attempts yet.</p>;
  const name = (id: string) => crews.find((c) => c.id === id)?.name ?? short(id);
  const byAction = new Map(actions.map((a) => [a.actionId, a]));
  return (
    <div className="overflow-x-auto">
      <table className="gl-table num">
        <thead><tr><th>Round</th><th>Crew</th><th>Status</th><th>Confirmations</th><th>Block</th><th>Tx</th><th /></tr></thead>
        <tbody>{list.slice().reverse().map((t) => {
          const a = byAction.get(t.action_id);
          return (
            <tr key={t.execution_id}>
              <td>{t.round}</td><td className="font-ui">{name(t.crew_id)}</td>
              <td>{a ? <StatusBadge stage={a.stage} /> : t.state}</td>
              <td>{t.confirmations ?? "-"}</td><td>{t.block_number ?? "-"}</td>
              <td>{t.tx_hash && t.state !== "simulated" ? <a className="gl-link" href={`${txs.explorer_tx}${t.tx_hash}`} target="_blank" rel="noreferrer">{short(t.tx_hash, 4)}</a> : <span className="text-line">{t.state === "simulated" ? "mock" : "none"}</span>}</td>
              <td>{a && <button className="gl-link" onClick={() => onInspect(a)}>Details</button>}</td>
            </tr>);
        })}</tbody>
      </table>
    </div>
  );
}
