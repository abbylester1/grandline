"use client";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { PrivyProvider, useIdentityToken, useLinkAccount, usePrivy, useUser } from "@privy-io/react-auth";

// One interface for both providers so pages never care which login is active.
export type Auth = {
  ready: boolean; authenticated: boolean; label: string | null; mode: "privy" | "dev";
  /** Privy only: opens the connect-wallet flow. `wallet` is the connected address, if any. */
  linkWallet?: () => void; wallet?: string | null;
  /** Privy only: changes whenever Privy issues a new identity token (e.g. after linking a wallet), so pages refetch /me. */
  identityKey?: string | null;
  /** Privy only: outcome of the last link attempt. */
  linkResult?: { ok: boolean; message: string } | null;
  login: (devName?: string) => void; logout: () => void; headers: () => Promise<Record<string, string>>;
};
const Ctx = createContext<Auth | null>(null);
export const useAuth = () => { const c = useContext(Ctx); if (!c) throw new Error("AuthProvider missing"); return c; };

/** LOCAL DEMO ONLY: matches the API's dev verifier (GRANDLINE_DEV_AUTH=1). Never use against a public API. */
function DevAuth({ children }: { children: React.ReactNode }) {
  const [name, setName] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => { setName(localStorage.getItem("grandline.dev.name")); setReady(true); }, []);
  const login = useCallback((n?: string) => {
    const v = (n ?? window.prompt("Demo captain name (letters, e.g. alice or bob)") ?? "").trim().toLowerCase().replace(/[^a-z0-9]/g, "");
    if (v) { localStorage.setItem("grandline.dev.name", v); setName(v); }
  }, []);
  const logout = useCallback(() => { localStorage.removeItem("grandline.dev.name"); setName(null); }, []);
  const value = useMemo<Auth>(() => ({
    ready, authenticated: !!name, label: name, mode: "dev", login, logout,
    headers: async (): Promise<Record<string, string>> => (name ? { Authorization: `Bearer dev:${name}` } : {}),
  }), [ready, name, login, logout]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

/** Privy: sends the access token as Bearer and the identity token in Privy's `privy-id-token` header (docs.privy.io). */
function PrivyBridge({ children }: { children: React.ReactNode }) {
  const { ready, authenticated, login, logout, getAccessToken, user } = usePrivy();
  const { refreshUser } = useUser();
  const { identityToken } = useIdentityToken();
  const [linkResult, setLinkResult] = useState<{ ok: boolean; message: string } | null>(null);
  // Linking issues a new identity token; ask Privy for it now so the API sees the wallet on the next request.
  const { linkWallet } = useLinkAccount({
    onSuccess: () => { setLinkResult({ ok: true, message: "Wallet connected." }); void refreshUser(); },
    onError: (e) => setLinkResult({ ok: false, message: `Wallet not connected: ${String(e).replace(/_/g, " ")}` }),
  });
  const value = useMemo<Auth>(() => ({
    ready, authenticated, mode: "privy",
    label: user?.email?.address ?? user?.wallet?.address ?? (authenticated ? "captain" : null),
    login: () => login(), logout: () => { void logout(); },
    linkWallet: () => { setLinkResult(null); linkWallet(); }, wallet: user?.wallet?.address ?? null,
    identityKey: identityToken ? identityToken.slice(-24) : null, linkResult,
    headers: async () => {
      const t = await getAccessToken();
      return t ? { Authorization: `Bearer ${t}`, ...(identityToken ? { "privy-id-token": identityToken } : {}) } : {};
    },
  }), [ready, authenticated, user, identityToken, login, logout, getAccessToken, linkWallet, linkResult]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function AuthProviders({ children }: { children: React.ReactNode }) {
  const appId = process.env.NEXT_PUBLIC_PRIVY_APP_ID;
  if (!appId) return <DevAuth>{children}</DevAuth>;
  return <PrivyProvider appId={appId} config={{
    appearance: {
      theme: "#FDFBF6", accentColor: "#A92B2B", showWalletLoginFirst: true,
      logo: "https://grandline1-one.vercel.app/brand/logo/grandline-primary.png",
      landingHeader: "Join the GRANDLINE crew",
      loginMessage: "Testnet only. No real funds.",
    },
    loginMethods: ["wallet", "email"], // existing wallet, or email
    embeddedWallets: {
      ethereum: { createOnLogin: "users-without-wallets" },
      solana: { createOnLogin: "users-without-wallets" },
    }, // email users can get wallets for either supported chain
  }}><PrivyBridge>{children}</PrivyBridge></PrivyProvider>;
}
