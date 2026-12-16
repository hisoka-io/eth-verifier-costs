#!/usr/bin/env bash
# Shows that the checks in this repository can fail. For each plant: copy the file, plant one wrong constant, run the
# check (must fail), restore the copy, prove the restore is byte-identical by sha256, run the check again (must pass).
# Usage: scripts/plant-check.sh [log dir]     exit 0 only when every plant went red and every restore went green.
set -uo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")/.."
LOG="${1:-runs/plant}"
mkdir -p "$LOG"
fails=0

plant() {
  local name=$1 file=$2 from=$3 to=$4; shift 4
  local orig; orig=$(sha256sum "$file" | cut -d' ' -f1)
  cp "$file" "$LOG/$name.orig"
  grep -qF -- "$from" "$file" || { echo "$name: anchor not found in $file"; fails=$((fails + 1)); return; }
  sed -i "s|$from|$to|" "$file"
  [ "$(sha256sum "$file" | cut -d' ' -f1)" != "$orig" ] ||
    { echo "$name: the plant did not change $file (anchor read as a sed pattern)"; fails=$((fails + 1)); return; }
  if "$@" >"$LOG/$name.red.log" 2>&1; then
    echo "$name: planted check PASSED (should fail)"; fails=$((fails + 1))
  else
    echo "$name: red as expected ($(tail -1 "$LOG/$name.red.log"))"
  fi
  cp "$LOG/$name.orig" "$file"
  local now; now=$(sha256sum "$file" | cut -d' ' -f1)
  [ "$now" = "$orig" ] || { echo "$name: restore differs ($now vs $orig)"; fails=$((fails + 1)); return; }
  if "$@" >"$LOG/$name.green.log" 2>&1; then
    echo "$name: restored $orig, green ($(tail -1 "$LOG/$name.green.log"))"
  else
    echo "$name: restored file still fails"; fails=$((fails + 1))
  fi
}

# A plant that edits saved data: back up every listed file, run the edit command, require a change, expect red,
# restore each file and prove it byte-identical by sha256, expect green.
plant_cmd() {
  local name=$1 files=$2 edit=$3; shift 3
  local f i=0 changed=0 restored=1
  local -a orig=()
  for f in $files; do orig+=("$(sha256sum "$f" | cut -d' ' -f1)"); cp "$f" "$LOG/$name.$i.orig"; i=$((i + 1)); done
  bash -c "$edit" >"$LOG/$name.edit.log" 2>&1 || { echo "$name: edit failed ($(tail -1 "$LOG/$name.edit.log"))"; fails=$((fails + 1)); }
  i=0
  for f in $files; do [ "$(sha256sum "$f" | cut -d' ' -f1)" != "${orig[$i]}" ] && changed=1; i=$((i + 1)); done
  if [ "$changed" -eq 0 ]; then
    echo "$name: the plant changed no file"; fails=$((fails + 1))
  elif "$@" >"$LOG/$name.red.log" 2>&1; then
    echo "$name: planted check PASSED (should fail)"; fails=$((fails + 1))
  else
    echo "$name: red as expected ($(grep -v '^==' "$LOG/$name.red.log" | grep -m1 -E '^  [0-9] |FAIL|MISMATCH|differ|trace failed|not the|SystemExit|Error' | cut -c1-150))"
  fi
  i=0
  for f in $files; do
    cp "$LOG/$name.$i.orig" "$f"
    [ "$(sha256sum "$f" | cut -d' ' -f1)" = "${orig[$i]}" ] || { echo "$name: restore of $f differs"; restored=0; }
    i=$((i + 1))
  done
  [ "$restored" -eq 1 ] || { fails=$((fails + 1)); return; }
  if "$@" >"$LOG/$name.green.log" 2>&1; then
    echo "$name: restored ${orig[*]}, green ($(tail -1 "$LOG/$name.green.log"))"
  else
    echo "$name: restored files still fail"; fails=$((fails + 1))
  fi
}

PJ="python3 -B scripts/plant_json.py"
UNIT=(python3 -B -m unittest discover -s txcost)
PROBES=(python3 -B probes/check.py probes/saved/20261213T0931Z-mainnet probes/saved/20261213T0931Z-sepolia probes/saved/20261213T0931Z-hoodi)

GLAM=(python3 -B glamsterdam/check.py glamsterdam/results/20261213T1029Z-mainnet-full glamsterdam/results/20261213T1029Z-sepolia-full glamsterdam/results/20261213T1029Z-hoodi-full)

plant floor-7623 txcost/txcost.py "FLOOR_PER_TOKEN_7623 = 10" "FLOOR_PER_TOKEN_7623 = 16" "${UNIT[@]}"
plant floor-7976 txcost/txcost.py "FLOOR_PER_BYTE_7976 = 64" "FLOOR_PER_BYTE_7976 = 60" "${UNIT[@]}"
plant base-2780 txcost/txcost.py "COLD_ACCOUNT_ACCESS = 3_000" "COLD_ACCOUNT_ACCESS = 9_000" "${UNIT[@]}"
plant zero-bytes txcost/txcost.py "zero = data.count(0)" "zero = 0" "${UNIT[@]}"
plant cpsb probes/check.py "CPSB = 1_530" "CPSB = 1_531" "${PROBES[@]}"
plant sstore-8038 probes/check.py "op = 12_100 +" "op = 5_000 +" "${PROBES[@]}"

ITEM=(python3 -B glamsterdam/check_itemized.py --osaka glamsterdam/results/20261213T1111Z-itemize-mainnet
  --glam glamsterdam/results/20261213T1111Z-itemize-sepolia --table glamsterdam/results/20261213T1111Z-itemized-table
  --osaka-replay glamsterdam/results/20261213T1029Z-mainnet-full --glam-replay glamsterdam/results/20261213T1029Z-sepolia-full
  --alone rows/results/20261213T1121Z-howl-ultrahonk)

plant create-access-2780 txcost/txcost.py "CREATE_ACCESS = 12_000" "CREATE_ACCESS = 13_000" "${GLAM[@]}"
plant base-cost-2780 txcost/txcost.py "TX_BASE_COST = 12_000" "TX_BASE_COST = 12_500" "${GLAM[@]}"

plant cpsb-itemized glamsterdam/itemize_table.py "COST_PER_STATE_BYTE = 1_530" "COST_PER_STATE_BYTE = 1_531" "${ITEM[@]}"
plant floor-7976-itemized txcost/txcost.py "FLOOR_PER_BYTE_7976 = 64" "FLOOR_PER_BYTE_7976 = 63" "${ITEM[@]}"

HX=(python3 -B glamsterdam/hash_exit_table.py glamsterdam/results/20261213T1129Z-hash-exit-forge/forge.log "$LOG/hash-exit.json")
plant hash-exit-base glamsterdam/hash_exit_table.py "ok = est == ex + base_cd and" "ok = est == ex + cd and" "${HX[@]}"

HXI=(python3 -B glamsterdam/hash_exit_itemized.py --forge glamsterdam/results/20261213T1129Z-hash-exit-forge/hash-exit.json
  --osaka glamsterdam/results/20261213T1142Z-hash-exit-itemize-mainnet --glam glamsterdam/results/20261213T1142Z-hash-exit-itemize-sepolia
  --glam-second glamsterdam/results/20261213T1141Z-hash-exit-itemize-sepolia-geth --out "$LOG/hxi")
plant cpsb-hash-exit glamsterdam/itemize_table.py "COST_PER_STATE_BYTE = 1_530" "COST_PER_STATE_BYTE = 1_529" "${HXI[@]}"
plant floor-hash-exit txcost/txcost.py "FLOOR_PER_BYTE_7976 = 64" "FLOOR_PER_BYTE_7976 = 640" "${HXI[@]}"

WHIR=(python3 -B rows/whir_staged.py --check --out rows/results/20261213T1151Z-howl-whir-staged)
plant floor-7976-whir txcost/txcost.py "FLOOR_PER_BYTE_7976 = 64" "FLOOR_PER_BYTE_7976 = 65" "${WHIR[@]}"
plant tamper-verdict-whir rows/whir_staged.py '"tamperedRejected": not returns_true(' '"tamperedRejected": returns_true(' "${WHIR[@]}"

TACIT=(python3 -B rows/tacit_blocks.py --replay rows/saved/tacit-starfish)
plant tacit-grouping rows/tacit_blocks.py "terminal if lo < pos(x)" "terminal if (0, 0) < pos(x)" "${TACIT[@]}"
plant tacit-floor-7623 txcost/txcost.py "FLOOR_PER_TOKEN_7623 = 10" "FLOOR_PER_TOKEN_7623 = 11" "${TACIT[@]}"

G16=(python3 -B rows/groth16_fixtures.py)
plant groth16-selector rows/groth16_fixtures.py 'VERIFY_SELECTOR = "ea50d0e4"' 'VERIFY_SELECTOR = "ea50d0e5"' "${G16[@]}"
plant groth16-proof-input fixtures/groth16-bls12-381/proofs/withdraw.json "4eceeb98a39c803b34e1" "4eceeb98a39c803b34e2" "${G16[@]}"

# Raw saved responses: each derived file is rebuilt from them, so an edit to the raw data alone turns red.
GR=glamsterdam/results
SAVED=(bash scripts/check-saved.sh)
plant_cmd raw-replay-response "$GR/20261213T1029Z-mainnet-full/response.json.gz" \
  "$PJ $GR/20261213T1029Z-mainnet-full/response.json.gz result.58.calls.0.gasUsed='\"0xf51e7\"'" "${GLAM[@]}"
plant_cmd replay-json-row "$GR/20261213T1029Z-mainnet-full/replay.json" \
  "$PJ $GR/20261213T1029Z-mainnet-full/replay.json rows.131.gasUsed=1004007" "${GLAM[@]}"
plant_cmd probe-raw-response probes/saved/20261213T0931Z-sepolia/sstore-fresh.response.json \
  "$PJ probes/saved/20261213T0931Z-sepolia/sstore-fresh.response.json result.0.calls.0.gasUsed='\"0x1e8c6\"'" "${PROBES[@]}"
UH=(python3 -B rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --check rows/results/20261213T1121Z-howl-ultrahonk)
plant_cmd verify-alone-raw rows/results/20261213T1121Z-howl-ultrahonk/mainnet/withdraw-honest.response.json.gz \
  "$PJ rows/results/20261213T1121Z-howl-ultrahonk/mainnet/withdraw-honest.response.json.gz result.0.calls.0.gasUsed='\"0xc95e0\"'" "${UH[@]}"
plant_cmd trace-counters-raw "$GR/20261213T1111Z-itemize-sepolia/responses.json.gz" \
  "$PJ $GR/20261213T1111Z-itemize-sepolia/responses.json.gz 92.result.regularGasUsed='\"0xf873d\"' 92.result.stateGasUsed='\"0x302fa\"'" "${ITEM[@]}"
plant_cmd stored-match-flag "$GR/20261213T1111Z-itemize-mainnet/itemized.json" \
  "$PJ $GR/20261213T1111Z-itemize-mainnet/itemized.json rows.0.matchesReplay=false" "${ITEM[@]}"
plant_cmd modexp-price glamsterdam/check_itemized.py \
  "sed -i 's/(16 if max(bl, ml) <= 32 else/(15 if max(bl, ml) <= 32 else/' glamsterdam/check_itemized.py" "${ITEM[@]}"
plant_cmd hash-exit-out-of-gas "$GR/20261213T1142Z-hash-exit-itemize-mainnet/itemized.json $GR/20261213T1142Z-hash-exit-itemize-mainnet/responses.json.gz" \
  "$PJ $GR/20261213T1142Z-hash-exit-itemize-mainnet/itemized.json rows.3.gasUsed=16777216 rows.3.error='\"out of gas\"' &&
   $PJ $GR/20261213T1142Z-hash-exit-itemize-mainnet/responses.json.gz 3.result.gasUsed='\"0x1000000\"' 3.result.error='\"out of gas\"'" "${HXI[@]}"
plant_cmd tornado-log-dropped rows/saved/tornado-withdraw-1eth/logs.response.json \
  "$PJ rows/saved/tornado-withdraw-1eth/logs.response.json result.113=DELETE" "${SAVED[@]}"

# Derived Markdown tables and the documents: each is rendered from the data and compared.
plant per-flow-md "$GR/20261213T1029Z-full-table/per-flow.md" "1,205,031" "1,205,032" "${SAVED[@]}"
plant itemized-md "$GR/20261213T1111Z-itemized-table/itemized.md" "+195,840 (128)" "+195,840 (127)" "${SAVED[@]}"
plant hash-exit-md "$GR/20261213T1142Z-hash-exit-itemized-table/hash-exit-itemized.md" "3,515,269" "3,515,296" "${SAVED[@]}"
plant readme-byte-mix README.md "+84 gas from the calldata byte mix" "+84 calldata bytes" "${SAVED[@]}"
plant results-emptied RESULTS.md "Sepolia 31, Hoodi" "Sepolia 29, Hoodi" "${SAVED[@]}"
plant results-block-range RESULTS.md "over blocks 26,612,024 to" "over blocks 26,612,025 to" "${SAVED[@]}"
plant results-modexp-count RESULTS.md "each of the 46 single-proof" "each of the 49 single-proof" "${SAVED[@]}"
plant results-table-cell RESULTS.md "1,205,055" "1,205,065" "${SAVED[@]}"

# Prose figures outside the tables: each is rendered from the data by check_docs.py and compared verbatim.
DOCS=(python3 -B scripts/check_docs.py)
plant results-plants-count RESULTS.md "plants 54 errors" "plants 34 errors" "${DOCS[@]}"
plant results-tacit-range RESULTS.md "+12.7% to +13.0%" "+12.7% to +13.1%" "${DOCS[@]}"
plant readme-floor-bound README.md "1 of 160 replayed on Sepolia" "0 of 160 replayed on Sepolia" "${DOCS[@]}"
plant results-later-note-pct RESULTS.md "+9.6% at depth 20" "+6.9% at depth 20" "${DOCS[@]}"

# Hoodi under live Glamsterdam rules (2026-12-16, pinned to block 4,221,749).
HL=$GR/20261216T0305Z-hoodi-live
HD=$GR/20261216T0307Z-hoodi-live-drpc
HGLAM=(python3 -B glamsterdam/check.py --table $GR/20261216T0305Z-hoodi-live-table $GR/20261213T1029Z-mainnet-full
  $GR/20261213T1029Z-sepolia-full $HL $HD $GR/20261213T1029Z-hoodi-full)
plant_cmd hoodi-live-raw-response "$HL/response.json.gz" \
  "$PJ $HL/response.json.gz result.51.calls.0.gasUsed='\"0x126340\"'" "${HGLAM[@]}"
plant_cmd hoodi-second-endpoint "$HD/response.json.gz $HD/replay.json" \
  "$PJ $HD/response.json.gz result.51.calls.0.gasUsed='\"0x126340\"' &&
   $PJ $HD/replay.json rows.131.gasUsed=1205056 rows.131.split.gas_used=1205056 rows.131.split.execution=1057804 rows.131.split.execution_max=1057804" \
  "${HGLAM[@]}"
plant_cmd hoodi-beyond-byte-mix "$HL/response.json.gz $HL/replay.json $HD/response.json.gz $HD/replay.json" \
  "for d in $HL $HD; do $PJ \$d/response.json.gz result.51.calls.0.gasUsed='\"0x126340\"' &&
   $PJ \$d/replay.json rows.131.gasUsed=1205056 rows.131.split.gas_used=1205056 rows.131.split.execution=1057804 rows.131.split.execution_max=1057804 || exit 1; done" \
  python3 -B glamsterdam/check.py $GR/20261213T1029Z-mainnet-full $GR/20261213T1029Z-sepolia-full $HL $HD
PROBES_H=(python3 -B probes/check.py probes/saved/20261216T0304Z-hoodi-glam-publicnode
  probes/saved/20261216T0304Z-hoodi-glam-ethpandaops probes/saved/20261216T0304Z-hoodi-glam-drpc)
plant_cmd hoodi-probe-raw probes/saved/20261216T0304Z-hoodi-glam-ethpandaops/sstore-fresh.response.json \
  "$PJ probes/saved/20261216T0304Z-hoodi-glam-ethpandaops/sstore-fresh.response.json result.0.calls.0.gasUsed='\"0x1e863\"'" \
  "${PROBES_H[@]}"
UHH=rows/results/20261216T0308Z-howl-ultrahonk-hoodi
plant_cmd hoodi-verify-alone-raw "$UHH/hoodi/withdraw-honest.response.json.gz" \
  "$PJ $UHH/hoodi/withdraw-honest.response.json.gz result.0.calls.0.gasUsed='\"0xc7e70\"'" \
  python3 -B rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --check $UHH
WHH=rows/results/20261216T0309Z-howl-whir-staged-hoodi
plant_cmd hoodi-whir-raw "$WHH/hoodi/transfer-honest.response.json.gz" \
  "$PJ $WHH/hoodi/transfer-honest.response.json.gz result.2.calls.0.gasUsed='\"0xf9f241\"'" \
  python3 -B rows/whir_staged.py --check --out $WHH
HITEM=(python3 -B glamsterdam/check_itemized.py --osaka $GR/20261213T1111Z-itemize-mainnet
  --glam $GR/20261216T0321Z-itemize-hoodi --table $GR/20261216T0321Z-itemized-table-hoodi
  --osaka-replay $GR/20261213T1029Z-mainnet-full --glam-replay $HL --alone rows/results/20261213T1121Z-howl-ultrahonk)
plant_cmd hoodi-trace-counter "$GR/20261216T0321Z-itemize-hoodi/responses.json.gz" \
  "$PJ $GR/20261216T0321Z-itemize-hoodi/responses.json.gz 92.result.regularGasUsed='\"0xf8d50\"'" "${HITEM[@]}"
plant_cmd hoodi-pinned-block "$WHH/source.json" "$PJ $WHH/source.json block=4221750" "${DOCS[@]}"
plant_cmd hoodi-whir-off-head "$WHH/hoodi/withdraw-tampered.response.json.gz" \
  "$PJ $WHH/hoodi/withdraw-tampered.response.json.gz result.0.parentHash='\"0x0000000000000000000000000000000000000000000000000000000000000000\"'" "${DOCS[@]}"
plant_cmd hoodi-whir-no-bal "$WHH/hoodi/transfer-honest.response.json.gz" \
  "$PJ $WHH/hoodi/transfer-honest.response.json.gz result.3.blockAccessListHash=DELETE" "${DOCS[@]}"
# Check 5 requires equal calldata length on every transaction, not only where the floor binds: a longer Hoodi row 131
# (floor not binding) must fail with the length message itself.
plant_cmd hoodi-calldata-length "$HL/replay.json" "$PJ $HL/replay.json rows.131.calldataBytes=8869" \
  python3 -B glamsterdam/check.py $GR/20261213T1029Z-mainnet-full $GR/20261213T1029Z-sepolia-full $HL
grep -q "differ in calldata length (8,868 and 8,869 bytes)" "$LOG/hoodi-calldata-length.red.log" ||
  { echo "hoodi-calldata-length: red without the calldata length failure"; fails=$((fails + 1)); }
plant_cmd hoodi-table-cell rows/TABLE.md "sed -i 's#| 818,799 | 818,799 |#| 818,799 | 818,798 |#' rows/TABLE.md" "${SAVED[@]}"
plant hoodi-safe-signature-list RESULTS.md "(transactions 37, 84, 90," "(transactions 37, 85, 90," "${DOCS[@]}"
plant_cmd hoodi-results-cell RESULTS.md "sed -i 's#| 39,743,760 | 39,743,760 |#| 39,743,760 | 39,743,761 |#' RESULTS.md" "${DOCS[@]}"

echo "plant-check: $fails failures"
[ "$fails" -eq 0 ]
