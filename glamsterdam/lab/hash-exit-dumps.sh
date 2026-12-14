#!/usr/bin/env bash
# Runs each hash exit gas case in a copy patched by patch-hash-exit-dump.sh, once per chain id, writing forge's state
# and the call right before the measured hashExit into <copy>/evc-dump/<chain>-<case>.*. The address in
# EVC_HASH_EXIT_EXTRA is the HashExitLib library forge links for the suite (seen as a call target missing from the
# dump; deterministic for this suite).
# Usage: hash-exit-dumps.sh <patched evm-contracts copy>     Env: FOUNDRY_SOLC (solc 0.8.28), forge 1.3.2.
set -uo pipefail
cd "${1:?usage}"
mkdir -p evc-dump
for chain in 1 11155111; do
  for t in key_first_exit_depth20 key_first_exit_depth32 key_first_exit_worst_scalar_depth32 key_later_note_depth20 key_later_note_depth32 account_first_exit_depth20 account_first_exit_depth32 bound_payout_depth32; do
    EVC_HASH_EXIT_EXTRA=0x57fddb5bf9b1660898bef442fc60ee4924cf6226 EVC_HASH_EXIT_DUMP=evc-dump/$chain-$t forge test --chain-id $chain --match-path test/invariant/HashExit.t.sol --match-test "test_gas_${t}" -vv > evc-dump/$chain-$t.forge.log 2>&1 || echo "FAIL $chain $t"
    grep -q 'PASS' evc-dump/$chain-$t.forge.log && echo "ok $chain $t $(ls -la evc-dump/$chain-$t.state.json 2>/dev/null | awk '{print $5}')"
  done
done
