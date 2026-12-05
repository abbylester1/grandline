import { Character, CrewEmblem, FACTION, ROLE_INFO, ROLES, type Role, type Side } from "./Brand";

/** Manga layer: one agent as an ink panel with its character art. */
export function AgentCard({ role, side, status, compact = false }: { role: Role; side: Side; status?: string; compact?: boolean }) {
  return (
    <figure className={`panel overflow-hidden ${compact ? "" : "shadow-[4px_4px_0_var(--gl-ink)]"}`}>
      <Character role={role} side={side} className="w-full" />
      <figcaption className={`border-t-2 border-ink ${compact ? "px-2 py-1" : "p-3"}`}>
        {!compact && <p className="font-body text-sm text-muted-ink">{ROLE_INFO[role].line}</p>}
        {status && <p className="num truncate text-xs text-slate" title={status}>{status}</p>}
      </figcaption>
    </figure>
  );
}

/** The three agents of one crew side by side. */
export function CrewLineup({ side, statuses, compact = false }: { side: Side; statuses?: Partial<Record<Role, string>>; compact?: boolean }) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {ROLES.map((r) => <AgentCard key={r} role={r} side={side} status={statuses?.[r]} compact={compact} />)}
    </div>
  );
}

/** Crew identity header: emblem, name, captain. */
export function CrewHeader({ side, name, captain, align = "left" }: { side: Side; name: string; captain?: string; align?: "left" | "right" }) {
  return (
    <div className={`flex items-center gap-3 ${align === "right" ? "flex-row-reverse text-right" : ""}`}>
      <CrewEmblem side={side} label={name} className="h-14 w-14 shrink-0" />
      <div className="min-w-0">
        <div className={`text-xs uppercase tracking-[0.25em] ${side === "A" ? "text-crimson" : "text-horizon"}`}>{FACTION[side]} · Crew {side}</div>
        <div className="headline truncate text-3xl">{name}</div>
        {captain && <div className="truncate font-body text-sm text-muted-ink">Captain {captain}</div>}
      </div>
    </div>
  );
}
