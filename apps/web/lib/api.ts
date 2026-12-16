export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export const EXPLORER_TX = process.env.NEXT_PUBLIC_EXPLORER_TX_URL ?? "https://sepolia.basescan.org/tx/";
export const SOLANA_EXPLORER_TX = process.env.NEXT_PUBLIC_SOLANA_EXPLORER_TX_URL ?? "https://explorer.solana.com/tx/";
export const UNIT = 10n ** 18n;

export type Deployment = { key: string; chain_type: "ethereum" | "solana"; chain_id: number | string; display_name: string; enabled: boolean; explorer_tx_base_url: string };

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; headers?: Record<string, string> } = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    method: opts.method ?? (opts.body ? "POST" : "GET"),
    headers: { "Content-Type": "application/json", ...(opts.headers ?? {}) },
    body: opts.body ? JSON.stringify(opts.body) : undefined,
    cache: "no-store",
  });
  const text = await res.text();
  // A gateway error (502/504) answers with HTML; show the status, not a JSON syntax error.
  let data: { detail?: unknown } | null = null;
  try { data = text ? JSON.parse(text) : null; } catch { if (res.ok) throw new ApiError(res.status, "The server sent an unreadable answer."); }
  if (!res.ok) throw new ApiError(res.status, typeof data?.detail === "string" ? data.detail : `HTTP ${res.status}`);
  return data as T;
}

// ---- types mirroring the API ----
export type Captain = { id: number; display_name: string | null; ens_name: string | null; wallet_address: string | null; wallet_chain_type?: "ethereum" | "solana" | null };
export type CrewDetail = { id: string; name: string; emblem: string | null; captain: Captain };
export type BattleStatus = "CREATED" | "CREWS_REGISTERED" | "ACTIVE" | "SETTLING" | "COMPLETED";
export type BattleSummary = { id: number; status: BattleStatus; creator_id: number; winner: string | null; crew_details: CrewDetail[]; starting_capital: string; duration_seconds: number; deployment_key?: string };
export type Battle = BattleSummary & {
  mode: "mock" | "onchain"; round: number; rounds_missed?: number; chain_finalize?: { ok: boolean; tx?: string[]; error?: string } | null; server_time: string; chain_id: number; pool_id: string; start_time: string | null; end_time: string | null;
  rules: { max_trade_usdc: number; max_slippage_bps: number; max_drawdown_bps: number; max_daily_loss_bps: number; duration_seconds: number; allowed_tokens: string[] };
};
export type Snapshot = { round: number; timestamp: string; nav: number; net_return_pct: number; drawdown_bps?: number };
export type Portfolio = { crew_id: string; nav: number; start_nav?: number; net_return_pct: number; balances?: Record<string, string>; halted?: boolean; snapshots: Snapshot[] };
export type Trade = { tx_hash: string; round: number; token_in: string; token_out: string; amount_in: string; amount_out: string; gas_cost: string; status: string };
export type Proposal = { round: number; signal: { signal: string; confidence: number; reasoning: string } | null; proposal: { token_in: string; token_out: string; amount_in: string; minimum_amount_out: string; slippage_bps: number } | null; decision: { decision: string; reason: string | null } | null; rejection_reason: string | null };
export type AgentStatus = { role: "navigator" | "trader" | "riskmaster"; status: string; last_event: { type: string; [k: string]: unknown } | null; hedera_account_id: string | null };
export type CrewResult = { crew_id: string; start_nav: number; final_nav: number; net_return_pct: number; max_drawdown_bps: number; trades: number; win_rate: number | null; rejected: number; risk_violations: number; gas_and_fees_paid: number; halted?: boolean };
export type Leaderboard = { status: BattleStatus; winner: string | null; ranking: { crew_id: string; nav: number | null; net_return_pct: number | null; max_drawdown_bps: number }[]; result: { winner: string | null; valuation_time: string; valuation_prices: Record<string, number>; crews: Record<string, CrewResult> } | null };
export type Economy = { revenue_tinybar: string; cost_tinybar: string; net_tinybar: string; entries: { agent: string; direction: "REVENUE" | "COST"; amount_tinybar: string; hashscan_url: string | null; purpose: string }[] };
export type Me = { id: number; wallet_address: string | null; wallet_chain_type?: "ethereum" | "solana" | null; ens_name: string | null; display_name: string | null; avatar?: string | null; crews: { id: string; name: string; emblem: string | null }[] };

// ---- action feed and transactions (GET /battles/{id}/events, /transactions) ----
export type EvidenceClass = "offchain_agent" | "application" | "onchain";
export type BattleEvent = {
  event_id: string; battle_id: number; crew_id: string | null; action_id: string; round: number | null;
  type: string; evidence_class: EvidenceClass; occurred_at: string; summary: string; payload: Record<string, unknown>;
  agent_proposal_id?: string; execution_id?: string; transaction_hash?: string; chain_id?: number;
};
export type EventPage = { events: BattleEvent[]; next: number; server_time: string };
export type TxState = "prepared" | "submitted" | "pending" | "included" | "confirmed" | "reverted" | "dropped" | "reorged" | "simulated";
export type DecodedLog = { name: string; address: string; log_index: number; [k: string]: unknown };
export type TxRecord = {
  execution_id: string; action_id: string; agent_proposal_id: string; battle_id: number; crew_id: string; round: number;
  chain_id: number; executor_address: string | null; tx_hash: string | null; submitted_at: string; state: TxState; settled: boolean;
  confirmations?: number; checked_at?: string; check_error?: string; engine_result: "confirmed" | "failed"; engine_error: string | null;
  proposal: { token_in: string; token_out: string; amount_in: string; minimum_amount_out: string; slippage_bps: number } | null;
  fill: { token_in: string; token_out: string; amount_in: string; amount_out: string } | null;
  block_number?: number; block_hash?: string; transaction_index?: number; from_?: string; to?: string;
  gas_used?: number; effective_gas_price?: string; gas_cost_wei?: string; logs?: DecodedLog[]; onchain_execution_id?: string;
};
export type TxList = { chain_id: number; mode: "mock" | "onchain"; confirmations_required: number; explorer_tx: string;
  hook_address: string | null; pool_id: string | null; onchain_battle_id: number | null;
  tokens: { symbol: string; address: string | null; decimals: number }[]; transactions: TxRecord[] };

export const NETWORKS: Record<number | string, string> = { 84532: "Base Sepolia", 31337: "Local Anvil", devnet: "Solana Devnet" };

export const fmtUsd =(n: number | null | undefined) => (n == null ? "-" : n.toLocaleString("en-US", { style: "currency", currency: "USD" }));
export const fmtPct = (n: number | null | undefined) => (n == null ? "-" : `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`);
export const fmtUnits = (s: string | undefined, dp = 2) => (s == null ? "-" : (Number(BigInt(s) * 10_000n / UNIT) / 10_000).toLocaleString("en-US", { maximumFractionDigits: dp }));
export const short = (s: string | null | undefined, n = 6) => (s ? (s.length > 2 * n + 2 ? `${s.slice(0, n + 2)}…${s.slice(-4)}` : s) : "-");

export type EnsAgent = { name: string; role: string; crew: string; context: string | null; endpoints: Record<string, string>; address: string | null };
export type EnsCrew = { registered?: boolean; crew: string; captain: string | null; payment_preference: { chain_id: number; token: string | null }[] | null; agents: Record<string, EnsAgent> };
