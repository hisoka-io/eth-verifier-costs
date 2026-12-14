#!/usr/bin/env bash
# Runs Howl's local rehearsal (patched by patch-rehearsal.sh) on an anvil at a target chain id with its clock started
# ahead of now, and exports every transaction into <out>/bundle/bundle.json while the chain still runs.
# Usage: make-bundle.sh <howl workspace> <chain id> <port> <out dir> [clock lead seconds, default 7200]
# Env: the Howl toolchain on PATH (Node 20-22, anvil 1.3.2, nargo 1.0.0 and bb 5.3.0 for the Howl head) and
# BB_NATIVE_PATH for the Kage settle proof.
set -euo pipefail
WS="$(realpath "${1:?usage}")"; CHAIN="${2:?usage}"; PORT="${3:?usage}"; OUT="${4:?usage}"; LEAD="${5:-7200}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EVC_CHAIN_ID="$CHAIN" bash "$HERE/patch-rehearsal.sh" "$WS"
mkdir -p "$OUT"; OUT="$(realpath "$OUT")"
export EVC_CHAIN_ID="$CHAIN" EVC_START_TS=$(( $(date +%s) + LEAD ))
export EVC_EXPORT="python3 $(realpath "$HERE/../export_bundle.py")"
echo "rehearsal at chain id $CHAIN, clock starts at $EVC_START_TS ($(date -u -d @"$EVC_START_TS" +%FT%TZ))"
cd "$WS/packages/evm-contracts"
REFUSAL_PORT=$((PORT + 1)) bash scripts/rehearse-local.sh "$PORT" "$OUT"
ls -la "$OUT/bundle/bundle.json"
