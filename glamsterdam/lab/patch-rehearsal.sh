#!/usr/bin/env bash
# Patches a Howl workspace exported at b17ae056 (hisoka-io/darkpool, Apache-2.0) so its local rehearsal
# (packages/evm-contracts/scripts/rehearse-local.sh) runs on an anvil whose chain id is EVC_CHAIN_ID, starts its clock at
# EVC_START_TS, and hands the live chain to EVC_EXPORT before it stops. Only chain-id guards and the rehearsal driver
# change; no contract, circuit or prover source is touched. Each edit is checked; a second run is a no-op.
# Usage: patch-rehearsal.sh <workspace>
set -euo pipefail
WS="$(realpath "${1:?usage: patch-rehearsal.sh <workspace>}")"
EVM="$WS/packages/evm-contracts"

edit() {  # edit <file> <python regex> <replacement> <marker that proves the edit is in>
  local file=$1 pattern=$2 repl=$3 marker=$4
  if grep -qF -- "$marker" "$file"; then return; fi
  python3 - "$file" "$pattern" "$repl" <<'EOF'
import re, sys
path, pattern, repl = sys.argv[1:4]
src = open(path).read()
out, n = re.subn(pattern, lambda m: repl, src, count=1, flags=re.M)
if n != 1:
    sys.exit(f"pattern not found in {path}: {pattern}")
open(path, "w").write(out)
EOF
  grep -qF -- "$marker" "$file" || { echo "edit did not land in $file" >&2; exit 1; }
}

# Chain-id guards: the rehearsal's "local chain" is EVC_CHAIN_ID when set.
edit "$EVM/scripts/deploy-target.ts" '^export const LOCAL_CHAIN_ID = 31337n;$' \
  'export const LOCAL_CHAIN_ID = BigInt(process.env.EVC_CHAIN_ID ?? "31337");' 'process.env.EVC_CHAIN_ID ?? "31337"'
edit "$EVM/scripts/gov/install-safe-stack.ts" '^export const LOCAL_CHAIN_ID = 31337n;$' \
  'export const LOCAL_CHAIN_ID = BigInt(process.env.EVC_CHAIN_ID ?? "31337");' 'process.env.EVC_CHAIN_ID ?? "31337"'
# deploy.ts: the rehearsal chain keeps the test-chain deploy rules it has at 31337.
edit "$EVM/scripts/deploy.ts" '^  AVALANCHE_FUJI_CHAIN_ID,\n\]\);' \
  '  AVALANCHE_FUJI_CHAIN_ID,
  ...(process.env.EVC_CHAIN_ID ? [BigInt(process.env.EVC_CHAIN_ID)] : []),
]);' '...(process.env.EVC_CHAIN_ID ? [BigInt(process.env.EVC_CHAIN_ID)] : [])'

R="$EVM/scripts/rehearse-local.sh"
edit "$R" '^CHAIN_ID=31337$' 'CHAIN_ID="${EVC_CHAIN_ID:-31337}"' 'CHAIN_ID="${EVC_CHAIN_ID:-31337}"'
edit "$R" '^anvil --port "\$PORT" --chain-id "\$CHAIN_ID" --accounts "\$ACCOUNTS" --mnemonic "\$MNEMONIC"' \
  'anvil --port "$PORT" --chain-id "$CHAIN_ID" --accounts "$ACCOUNTS" --mnemonic "$MNEMONIC" ${EVC_START_TS:+--timestamp "$EVC_START_TS"}' \
  '${EVC_START_TS:+--timestamp "$EVC_START_TS"}'
# Every hardhat step runs under env -i with an explicit list; EVC_CHAIN_ID must reach the patched guards.
edit "$R" '^RUN_ENV=\($' 'RUN_ENV=(
  "EVC_CHAIN_ID=${CHAIN_ID}"' '"EVC_CHAIN_ID=${CHAIN_ID}"'
# The public-chain-id refusal step names Sepolia's id, which can be the target itself: skipped under EVC_CHAIN_ID.
edit "$R" '^PUBLIC_CHAIN_ID=11155111$' 'PUBLIC_CHAIN_ID=11155111
if [ -n "${EVC_CHAIN_ID:-}" ]; then echo "  [skip] refusal step (rehearsal at chain id ${CHAIN_ID})"; else' \
  '[skip] refusal step'
edit "$R" '^(echo "  \[ok\] chain id \$\{PUBLIC_CHAIN_ID\}: block number 0, deployer nonce 0")$' \
  'echo "  [ok] chain id ${PUBLIC_CHAIN_ID}: block number 0, deployer nonce 0"
fi # end of the skipped refusal step' 'fi # end of the skipped refusal step'
# The wallet client needs --chain-id for a pool off 31337.
edit "$R" '--seed-file "\$WORK/client-seed" --unlocked "\$CLIENT"$' \
  '--seed-file "$WORK/client-seed" --unlocked "$CLIENT" ${EVC_CHAIN_ID:+--chain-id "$CHAIN_ID"}' \
  '${EVC_CHAIN_ID:+--chain-id "$CHAIN_ID"}'
# Hand the live chain to the exporter right before the summary, while anvil still runs.
edit "$R" '^echo "\[11/11\] Gas per step\.\.\."$' \
  'if [ -n "${EVC_EXPORT:-}" ]; then echo "[export] ${EVC_EXPORT}"; EVC_STEPS="$STEPS" ${EVC_EXPORT} "$RPC" "$WORK" || fail "export"; fi
echo "[11/11] Gas per step..."' '[export] ${EVC_EXPORT}'

# The rehearsal's deploy config names its chain id.
CFG="$EVM/deploy-config/localhost.json"
python3 - "$CFG" "${EVC_CHAIN_ID:-31337}" <<'EOF'
import json, sys
path, cid = sys.argv[1], int(sys.argv[2])
cfg = json.load(open(path))
cfg["chainId"] = cid
json.dump(cfg, open(path, "w"), indent=2)
open(path, "a").write("\n")
EOF
echo "patched $WS for chain id ${EVC_CHAIN_ID:-31337}"
