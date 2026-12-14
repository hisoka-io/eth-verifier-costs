#!/usr/bin/env bash
# Runs Howl's own hash exit gas cases (test/invariant/HashExit.t.sol, test_gas_*) with forge and writes their figures
# as JSON. The hash exit harness (contracts/test/hash-exit/DarkPoolHashExitHarness.sol) is a test contract, outside
# the rehearsal; patch-hash-exit-dump.sh and hash-exit-dumps.sh write the per-case state that its traces start from.
# Usage: hash-exit-forge.sh <Howl evm-contracts dir at b17ae056, with node_modules installed> <out dir>
# Env: FOUNDRY_SOLC may point at a solc 0.8.28 binary (the suite's pin); forge 1.3.2.
set -euo pipefail
SRC="$(realpath "${1:?usage}")"; OUT="${2:?usage}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$OUT"; OUT="$(realpath "$OUT")"
cd "$SRC"
forge test --match-path test/invariant/HashExit.t.sol --match-test test_gas -vv | tee "$OUT/forge.log"
python3 -B "$HERE/../hash_exit_table.py" "$OUT/forge.log" "$OUT/hash-exit.json"
