#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$repo_root"

echo "[qa] API regression and Solana deployment tests"
./.venv/bin/pytest agents/tests/test_solana.py agents/tests/test_jupiter_http.py agents/tests/test_solana_rpc.py apps/api/tests/test_api.py apps/api/tests/test_deployments.py -q

echo "[qa] Web TypeScript check"
(cd apps/web && npx tsc --noEmit --incremental false)

echo "[qa] Diff hygiene"
git diff --check

if [[ -n "${SOLANA_RPC_URL:-}" ]]; then
  echo "[qa] Solana RPC configured; live devnet smoke tests remain opt-in."
else
  echo "[qa] Solana RPC not configured; live devnet smoke tests skipped (expected locally)."
fi

echo "[qa] PASS"
