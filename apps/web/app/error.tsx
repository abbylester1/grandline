"use client";
import Link from "next/link";
import { Emblem } from "@/components/Brand";

// Route-level error boundary: keeps the nav and offers a retry instead of the bare Next.js error screen.
export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="mx-auto max-w-xl px-4 py-20 text-center" role="alert">
      <Emblem decorative className="mx-auto w-28" />
      <p className="kicker mt-6">Rough waters</p>
      <h1 className="headline mt-1 text-6xl">Something broke</h1>
      <p className="mt-3 font-body text-muted-ink">This page hit an error. Your crews and battles are safe on the server.</p>
      <div className="mt-6 flex justify-center gap-3">
        <button type="button" className="btn btn-primary" onClick={reset}>Try again</button>
        <Link className="btn btn-ghost" href="/lobby">Arena</Link>
      </div>
    </div>
  );
}
