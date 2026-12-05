import Link from "next/link";
import { Emblem } from "@/components/Brand";

export default function NotFound() {
  return (
    <div className="mx-auto max-w-xl px-4 py-20 text-center">
      <Emblem decorative className="mx-auto w-28" />
      <p className="kicker mt-6">Off the chart</p>
      <h1 className="headline mt-1 text-6xl">Page not found</h1>
      <p className="mt-3 font-body text-muted-ink">No page sails at this address.</p>
      <div className="mt-6 flex justify-center gap-3"><Link className="btn btn-primary" href="/">Home</Link><Link className="btn btn-ghost" href="/lobby">Arena</Link></div>
    </div>
  );
}
