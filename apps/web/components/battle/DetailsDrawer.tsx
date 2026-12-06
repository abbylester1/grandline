"use client";
import { useEffect, useRef, type ReactNode } from "react";

/** Full lists (timeline, transactions, risk, economy) live here so the page itself stays short. Native modal dialog: Esc closes, focus stays inside. */
export function DetailsDrawer({ open, onClose, children }: { open: boolean; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className="gl-drawer gl-details" aria-label="Battle details" onClose={onClose} onClick={(e) => { if (e.target === ref.current) onClose(); }}>
      <div className="gl-drawer__panel arena-dark gl-details__panel">
        <div className="mb-3 flex items-center justify-between"><h2 className="headline text-3xl">Battle details</h2>
          <button type="button" className="btn btn-ghost !py-1 text-sm" onClick={onClose}>Close</button></div>
        {open && children}
      </div>
    </dialog>);
}
