#!/usr/bin/env bash
# Every offline check over the saved data: rule probes, per-flow replays, per-flow itemization and verifier rows, each
# rebuilt from its raw saved responses; rebuilds of every derived table that must equal the committed ones; and the
# numbers in README.md and RESULTS.md against the data. No network. Exit 0 only when all pass.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
ITEM=20261213T1111Z
fails=0
run() { echo "== $*"; "$@" || fails=$((fails + 1)); }
run python3 -B probes/check.py probes/saved/20261213T0931Z-mainnet probes/saved/20261213T0931Z-sepolia \
  probes/saved/20261213T0931Z-hoodi probes/saved/20261213T0954Z-hoodi-drpc-prefork \
  probes/saved/20261213T0954Z-hoodi-drpc-at-fork probes/saved/20261216T0304Z-hoodi-glam-publicnode \
  probes/saved/20261216T0304Z-hoodi-glam-ethpandaops probes/saved/20261216T0304Z-hoodi-glam-drpc
run python3 -B glamsterdam/check.py --table glamsterdam/results/20261213T1029Z-full-table \
  glamsterdam/results/20261213T1029Z-mainnet-full \
  glamsterdam/results/20261213T1029Z-sepolia-full glamsterdam/results/20261213T1029Z-hoodi-full
# Hoodi under live Glamsterdam rules (2026-12-16, pinned to block 4,221,749): the per-flow table with the live Hoodi
# column, a second endpoint's replay and the 2026-12-13 Hoodi replay, each equal to the live one (check 6).
run python3 -B glamsterdam/check.py --table glamsterdam/results/20261216T0305Z-hoodi-live-table \
  glamsterdam/results/20261213T1029Z-mainnet-full glamsterdam/results/20261213T1029Z-sepolia-full \
  glamsterdam/results/20261216T0305Z-hoodi-live glamsterdam/results/20261216T0307Z-hoodi-live-drpc \
  glamsterdam/results/20261213T1029Z-hoodi-full
run python3 -B glamsterdam/check_itemized.py --osaka glamsterdam/results/$ITEM-itemize-mainnet \
  --glam glamsterdam/results/$ITEM-itemize-sepolia --table glamsterdam/results/$ITEM-itemized-table \
  --osaka-replay glamsterdam/results/20261213T1029Z-mainnet-full \
  --glam-replay glamsterdam/results/20261213T1029Z-sepolia-full --alone rows/results/20261213T1121Z-howl-ultrahonk
run python3 -B glamsterdam/check_itemized.py --osaka glamsterdam/results/$ITEM-itemize-mainnet \
  --glam glamsterdam/results/20261216T0321Z-itemize-hoodi --table glamsterdam/results/20261216T0321Z-itemized-table-hoodi \
  --osaka-replay glamsterdam/results/20261213T1029Z-mainnet-full \
  --glam-replay glamsterdam/results/20261216T0305Z-hoodi-live --alone rows/results/20261213T1121Z-howl-ultrahonk
tmp=$(mktemp -d)
HX=20261213T1142Z
run python3 -B glamsterdam/hash_exit_itemized.py --forge glamsterdam/results/20261213T1129Z-hash-exit-forge/hash-exit.json \
  --osaka glamsterdam/results/$HX-hash-exit-itemize-mainnet --glam glamsterdam/results/$HX-hash-exit-itemize-sepolia \
  --glam-second glamsterdam/results/20261213T1141Z-hash-exit-itemize-sepolia-geth --out "$tmp/hxi"
for f in hash-exit-itemized.json hash-exit-itemized.md; do
  cmp -s "$tmp/hxi/$f" glamsterdam/results/$HX-hash-exit-itemized-table/$f ||
    { echo "== hash exit itemized $f differs from the committed one"; fails=$((fails + 1)); }
done
run python3 -B glamsterdam/hash_exit_table.py glamsterdam/results/20261213T1129Z-hash-exit-forge/forge.log "$tmp/hash-exit.json"
cmp -s "$tmp/hash-exit.json" glamsterdam/results/20261213T1129Z-hash-exit-forge/hash-exit.json ||
  { echo "== hash exit JSON differs from the committed one"; fails=$((fails + 1)); }
run python3 -B rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --check rows/results/20261213T1121Z-howl-ultrahonk
run python3 -B rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --check rows/results/20261216T0308Z-howl-ultrahonk-hoodi
run python3 -B rows/groth16_fixtures.py
run bash -c 'cd fixtures/groth16-bls12-381 && sha256sum --quiet -c SHA256SUMS'
run bash -c 'cd fixtures/howl-whir-staged && sha256sum --quiet -c SHA256SUMS'
run python3 -B rows/verify_alone.py --fixtures fixtures/groth16-bls12-381 --check rows/results/20261213T1127Z-groth16-bls12-381
run python3 -B rows/verify_alone.py --fixtures fixtures/groth16-bls12-381 --check rows/results/20261216T0309Z-groth16-bls12-381-hoodi
run python3 -B rows/whir_staged.py --check --out rows/results/20261213T1151Z-howl-whir-staged
run python3 -B rows/whir_staged.py --check --out rows/results/20261216T0309Z-howl-whir-staged-hoodi
run python3 -B rows/tacit_blocks.py --replay rows/saved/tacit-starfish
cp rows/TABLE.md "$tmp/TABLE.md"; cp rows/table.json "$tmp/table.json"
run python3 -B rows/build_table.py >/dev/null
if cmp -s rows/TABLE.md "$tmp/TABLE.md" && cmp -s rows/table.json "$tmp/table.json"; then
  echo "== verifier table rebuilt from saved data: identical"
else
  echo "== verifier table rebuilt from saved data: DIFFERS"; fails=$((fails + 1))
  cp "$tmp/TABLE.md" rows/TABLE.md; cp "$tmp/table.json" rows/table.json
fi
rm -rf "$tmp"
run python3 -B scripts/check_docs.py
echo "check-saved: $fails failures"
[ "$fails" -eq 0 ]
