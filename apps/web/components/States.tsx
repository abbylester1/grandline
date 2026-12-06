"use client";
import Link from "next/link";
import { useAuth } from "@/lib/auth";

/** Plain-words explainer shown next to every login button. */
export function LoginHint() {
  return (
    <p className="mt-2 max-w-md text-sm text-slate">
      <strong>Have a wallet?</strong> Pick it in the next step. <strong>No wallet?</strong> Use your email and we create a free one for you.
      Testnet only: no real funds.
    </p>
  );
}

/** Logged-out wall: same container and heading style as the page it replaces, with a way forward. */
export function LoginGate({ kicker, title, children }: { kicker: string; title: string; children?: React.ReactNode }) {
  const auth = useAuth();
  return (
    <div className="mx-auto max-w-7xl px-4 py-10">
      <p className="kicker">{kicker}</p>
      <h1 className="headline mt-1 text-6xl">{title}</h1>
      {children}
      <button className="btn btn-primary mt-6" onClick={() => auth.login()}>Log in</button>
      <LoginHint />
    </div>
  );
}

/** Load failure for a battle page. A 404/422 means the id is not a battle; anything else may be transient. */
export function BattleError({ id, error }: { id: string; error: string }) {
  const missing = /not found|HTTP (404|422)/i.test(error);
  return (
    <div className="mx-auto max-w-7xl px-4 py-20 text-center">
      <p className="kicker">{missing ? "Off the chart" : "Connection lost"}</p>
      <h1 className="headline mt-1 text-6xl">{missing ? "Battle not found" : "Could not load battle"}</h1>
      <p className="mt-3 font-body text-muted-ink" role="alert">{missing ? `No battle #${id} exists.` : `${error}. Try again in a moment.`}</p>
      <div className="mt-6 flex justify-center gap-3"><Link className="btn btn-primary" href="/lobby">Back to the lobby</Link></div>
    </div>
  );
}
