# REPRODUCE

Requirements: Python 3.10 or newer (standard library only); `bash`, `sed` and `sha256sum` for the offline checks;
`gzip` for the live replays. Live steps need network access to public, keyless JSON-RPC endpoints; every call is a
read (`eth_simulateV1`, `eth_getTransactionReceipt` and the like). Nothing is signed or sent. Regenerating the Howl
bundles additionally needs the toolchain in section 4.

## 1. Offline, from the saved data (under a minute, most of it `plant-check.sh`)

```
python3 -B -m unittest discover -s txcost -v           # 12 known-answer tests, incl. two saved mainnet receipts
bash scripts/check-saved.sh                             # all checks below, and a rebuild of rows/TABLE.md
bash scripts/plant-check.sh                             # 54 planted errors: each red, restored by sha256, green
```
`check-saved.sh` runs, on the saved data only: `probes/check.py` (72 probe rows, each summary rebuilt from the raw
responses, against the EIP derivations), `glamsterdam/check.py --table` (the three full replays of 2026-12-13 and,
in a second run, the two live Hoodi replays of 2026-12-16, each replay.json rebuilt from its raw request and response
and the committed bundle; the per-flow tables rebuilt), `glamsterdam/check_itemized.py` (per-flow traces on Sepolia
and on live Hoodi rebuilt from the raw responses, verifier frames, the verifier-alone rows, MODEXP repricing; the
itemized tables rebuilt), `glamsterdam/hash_exit_itemized.py` and `hash_exit_table.py` (the
hash exit, rebuilt from the raw traces and the forge log), `rows/groth16_fixtures.py` (the Groth16 verify() calldata
rebuilt from the saved proofs), `rows/verify_alone.py --check` (the UltraHonk and Groth16
verifier-alone rows rebuilt from their raw responses, the 2026-12-13 runs and the Hoodi runs of 2026-12-16),
`rows/whir_staged.py --check` (the staged WHIR flows, both dates),
`rows/tacit_blocks.py --replay` (Tacit's landed blocks), `rows/build_table.py` (whose output must equal the committed
table; it also re-derives the Tornado and Privacy Pools selection and block range from the saved `eth_getLogs`) and
`scripts/check_docs.py` (every table row and headline number of README and RESULTS rendered from the data).
Checksums (`check-saved.sh` checks the two fixture lists): `sha256sum -c glamsterdam/bundles/SHA256SUMS` from the
repository root; `(cd fixtures/howl-whir-staged && sha256sum -c SHA256SUMS)` and
`(cd fixtures/groth16-bls12-381 && sha256sum -c SHA256SUMS)` from their own directories. To rebuild the per-flow tables by hand:
```
D=20261213T1029Z; I=20261213T1111Z
python3 -B glamsterdam/table.py --base glamsterdam/results/$D-mainnet-full \
  --glam glamsterdam/results/$D-sepolia-full --glam glamsterdam/results/$D-hoodi-full --out runs/table
python3 -B glamsterdam/itemize_table.py --osaka glamsterdam/results/$I-itemize-mainnet \
  --glam glamsterdam/results/$I-itemize-sepolia --osaka-replay glamsterdam/results/$D-mainnet-full \
  --glam-replay glamsterdam/results/$D-sepolia-full --out runs/itemized
```
The Hoodi runs under live Glamsterdam rules (2026-12-16, pinned to Hoodi block 4,221,749) rebuild the same way:
```
H=glamsterdam/results/20261216T0305Z-hoodi-live; HI=glamsterdam/results/20261216T0321Z-itemize-hoodi
python3 -B glamsterdam/table.py --base glamsterdam/results/$D-mainnet-full \
  --glam glamsterdam/results/$D-sepolia-full --glam $H --out runs/table-hoodi-live
python3 -B glamsterdam/itemize_table.py --osaka glamsterdam/results/$I-itemize-mainnet --glam $HI \
  --osaka-replay glamsterdam/results/$D-mainnet-full --glam-replay $H --out runs/itemized-hoodi
```
`check-saved.sh` compares both with `glamsterdam/results/20261216T0305Z-hoodi-live-table` and
`20261216T0321Z-itemized-table-hoodi`, and `glamsterdam/check.py` also requires the second Hoodi replay (drpc) and
the 2026-12-13 Hoodi replay to equal the live one transaction by transaction, and Hoodi and Sepolia to differ only by
the calldata byte mix (its checks 5 and 6).

## 2. Live probes (a minute)

```
python3 probes/probe.py --rpc https://ethereum-rpc.publicnode.com --out runs/probes-mainnet
python3 probes/probe.py --rpc https://ethereum-sepolia-rpc.publicnode.com --out runs/probes-sepolia
for u in https://ethereum-hoodi-rpc.publicnode.com https://rpc.hoodi.ethpandaops.io https://hoodi.drpc.org; do
  python3 probes/probe.py --rpc $u --block <a recent Hoodi block> --out runs/probes-hoodi-$(echo $u | cut -d/ -f3)
done
python3 probes/check.py runs/probes-*/
```
`--block` pins the probes to one block (default: the latest); every Hoodi run of 2026-12-16 used block 4,221,749.
Glamsterdam is live on Hoodi since 2026-12-15 19:12:24 UTC, so a plain run there now shows Glamsterdam prices. The
2026-12-13 runs, taken before the fork, are saved too: Osaka at the head and, through drpc, a block stamped at the
activation second (`--time 1797361944`, `probes/saved/20261213T0954Z-hoodi-drpc-at-fork`).

## 3. Live replays of the saved Howl bundles (a few minutes, estimated)

The bundles in `glamsterdam/bundles/` (sha256 in `SHA256SUMS`, checked from the repository root) carry real proofs bound to each chain id and a clock
that starts at 2027-02-01T00:00Z, so they replay on top of the live chain until that date.

```
mkdir -p runs
for n in mainnet sepolia hoodi; do gzip -dc glamsterdam/bundles/$n.json.gz > runs/$n-bundle.json; done
python3 glamsterdam/replay.py --rpc https://eth.drpc.org --bundle runs/mainnet-bundle.json --out runs/mainnet
python3 glamsterdam/replay.py --rpc https://rpc.sepolia.ethpandaops.io --bundle runs/sepolia-bundle.json --out runs/sepolia
python3 glamsterdam/replay.py --rpc https://rpc.hoodi.ethpandaops.io --bundle runs/hoodi-bundle.json --out runs/hoodi
python3 glamsterdam/check.py runs/mainnet runs/sepolia runs/hoodi
```
`--block <number>` replays on top of a given block in place of the latest; the saved Hoodi replays of 2026-12-16 used
`--block 4221749` on ethpandaops and on drpc (both accepted the full request and its gas on that day).
`replay.py` exits 1 here because of the one known revert (`revealFreeze`, RESULTS section 5); `check.py` accepts that
one by name and nothing else. Add `--upto "Kage settleSwap"` for the 80-transaction prefix. Endpoint notes from
2026-12-13: the endpoints above accepted the full replays. Another endpoint needs a request body limit above the
1.6 MB of a full replay (publicnode's Sepolia and Hoodi endpoints answered HTTP 503 to the replay requests) and enough
simulation gas for the deploy under Glamsterdam, about 490M (drpc's free plan served the mainnet replay; its Hoodi gas
cap, "Client adjustable limit reached", stops the full bundle at the deploy, and Sepolia sits outside that plan). Gas
may differ from the saved run where the live chain's state differs (for example a created address that gained a
balance), which `replay.json` reports per transaction.

## 3a. Per-flow traces, itemized by EIP (about 10 minutes, estimated; needs anvil 1.3.2)

`prestate.py` rebuilds a bundle's chain on a local anvil (port 31500 to 31999, stopped on exit), checks that every
transaction reproduces its block, status and gasUsed, and saves the whole state before each flow (about 14 MB, in
`runs/`). `itemize.py` traces each flow alone on the public endpoint from that state and checks each total against the
saved replay. `--check-prestate` refuses to send if a rebuilt state's sha256 differs from the one in the saved run.
```
I=20261213T1111Z; D=20261213T1029Z
for n in mainnet sepolia; do
  python3 glamsterdam/prestate.py --bundle glamsterdam/bundles/$n.json.gz --port 31710 --out runs/prestate-$n
done
python3 glamsterdam/itemize.py --rpc https://eth.drpc.org --calls-only --prestate runs/prestate-mainnet/prestate.json.gz \
  --replay glamsterdam/results/$D-mainnet-full/replay.json --check-prestate glamsterdam/results/$I-itemize-mainnet/itemized.json \
  --out runs/itemize-mainnet
python3 glamsterdam/itemize.py --rpc https://rpc.sepolia.ethpandaops.io --gas 150000000 \
  --prestate runs/prestate-sepolia/prestate.json.gz --replay glamsterdam/results/$D-sepolia-full/replay.json \
  --check-prestate glamsterdam/results/$I-itemize-sepolia/itemized.json --out runs/itemize-sepolia
```
For Hoodi under its live Glamsterdam rules (2026-12-16; the ethpandaops endpoint served Geth, Besu and reth):
```
python3 glamsterdam/prestate.py --bundle glamsterdam/bundles/hoodi.json.gz --port 31712 --out runs/prestate-hoodi
python3 glamsterdam/itemize.py --rpc https://rpc.hoodi.ethpandaops.io --gas 150000000 --block 4221749 \
  --prestate runs/prestate-hoodi/prestate.json.gz --replay glamsterdam/results/20261216T0305Z-hoodi-live/replay.json \
  --out runs/itemize-hoodi
```
The Sepolia endpoint rotates between clients (reth, Nethermind, ethrex, Geth and others were seen on 2026-12-13);
the client of each trace is recorded. The bundles' clock starts at 2027-02-01, so these run until that date.

## 4. Regenerate a bundle from Howl's source (about 5 minutes per network after the build, estimated)

Toolchain used: Node 20.19.0 with pnpm 10.24.0, nargo 1.0.0, bb 5.3.0 (also as `BB_NATIVE_PATH` for the Kage settle
proof), anvil/cast 1.3.2, jq, all on `PATH`. The bundles here were made from a `git archive` export of the same commit
(the package sources, lockfile and workspace files); a clone works the same way.

```
git clone https://github.com/hisoka-io/darkpool howl && git -C howl checkout b17ae056
(cd howl && pnpm install --frozen-lockfile && pnpm build)
bash glamsterdam/lab/make-bundle.sh howl 560048 31511 runs/hoodi-bundle-run <clock lead in seconds>
```
`make-bundle.sh` applies `glamsterdam/lab/patch-rehearsal.sh` (chain-id guards and the rehearsal driver only: no
contract, circuit or prover source changes), runs Howl's `scripts/rehearse-local.sh` on an anvil at the given chain
id with its clock started the given number of seconds ahead, and writes `<out>/bundle/bundle.json` while the chain
still runs. Use 1 (mainnet), 11155111 (Sepolia) or 560048 (Hoodi). The clock must start after the target's latest
block and, for Hoodi, on one side of its fork time.

## 5. Verifier rows

```
python3 rows/groth16_bls12_381.py --rpc https://ethereum-rpc.publicnode.com \
  --rpc https://ethereum-sepolia-rpc.publicnode.com --rpc https://ethereum-hoodi-rpc.publicnode.com --out runs/g16
python3 rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --row howl-ultrahonk \
  --rpc https://ethereum-rpc.publicnode.com --rpc https://ethereum-sepolia-rpc.publicnode.com \
  --rpc https://ethereum-hoodi-rpc.publicnode.com --out runs/uh
python3 txcost/txcost.py --rpc https://eth.drpc.org 0xa1043fe51b829bbcc6dacadc47edb3a59048547b80537ca8798f7dc6ccf1dcbb
python3 rows/find_withdrawals.py --rpc https://ethereum.publicnode.com --address 0x47CE0C6eD5B0Ce3d3A51fdb1C52DC66a7c3c2936 \
  --event "Withdrawal(address,bytes32,address,uint256)" --to <a recent block> --window 9000 --count 5 --save runs/tc
python3 txcost/txcost.py --rpc https://ethereum.publicnode.com <the hashes it prints>
python3 rows/whir_staged.py --fixtures fixtures/howl-whir-staged --rpc https://eth.drpc.org \
  --rpc https://rpc.sepolia.ethpandaops.io --rpc https://rpc.hoodi.ethpandaops.io --out runs/whir
python3 rows/tacit_blocks.py --rpc https://ethereum-rpc.publicnode.com --trace-rpc https://eth.drpc.org \
  --to <a recent block> --count 5 --save runs/tacit
python3 rows/build_table.py --groth16 runs/g16 --ultrahonk runs/uh --whir runs/whir
```
The staged WHIR flows send 1.1 to 1.4 MB per request; the endpoints above accepted them on 2026-12-13. Expected: each
network prints `honest True tampered rejected True`; mainnet prints 39,419,946 (transfer) and 50,144,895 (withdraw),
as Hoodi did under Osaka on 2026-12-13. Under its live Glamsterdam rules Hoodi printed Sepolia's 39,743,760 and
50,474,025 on 2026-12-16 (MEASURED). The Hoodi verifier runs of that day, saved with a `-hoodi` suffix and read by
`build_table.py` for the table's Hoodi column, were:
```
B=4221749
python3 rows/verify_alone.py --fixtures fixtures/howl-ultrahonk --row howl-ultrahonk \
  --rpc https://ethereum-hoodi-rpc.publicnode.com --block $B --out runs/uh-hoodi
python3 rows/groth16_bls12_381.py --rpc https://ethereum-hoodi-rpc.publicnode.com --block $B --out runs/g16-hoodi
python3 rows/whir_staged.py --fixtures fixtures/howl-whir-staged --rpc https://rpc.hoodi.ethpandaops.io --block $B \
  --out runs/whir-hoodi
```
publicnode serves the state of recent blocks (on 2026-12-16 it answered a block about 300 back with a historical-state
error), so pin a block close to the head for it.
`tacit_blocks.py` picks the latest landings at the block you name, so its totals are new transactions each time;
on 2026-12-13 they were 20,459,200 to 20,492,390 per landed block. `build_table.py` reads Tacit's committed saved
run (`rows/saved/tacit-starfish`); point a copy there to rebuild with a new run.
The Groth16 fixtures rebuild from their sources: `python3 rows/groth16_fixtures.py --solc <path to solc 0.8.30>`
compiles `fixtures/groth16-bls12-381/src/*.sol` (optimizer on, 200 runs, EVM prague, source key `src/<Name>.sol`)
and encodes verify() calldata from `proofs/*.json`, then compares both with the committed hex files byte for byte
(`--write` rewrites them). The verifiers and proofs were generated by Hisoka's Groth16/BLS12-381 lab from Howl's
withdraw and deposit statements; their verifying keys come from a single-party circuit-specific setup that the lab's
nbls draws from the OS random source, so they are measurement keys only (no ceremony).
The Howl verifier fixtures come from the traced flows: `rows/extract_howl_verify.py --prestate
runs/prestate-mainnet/prestate.json.gz --itemize glamsterdam/results/20261213T1111Z-itemize-mainnet --out <dir>`
rewrites them byte for byte (their sha256 are in `fixtures/howl-ultrahonk/manifest.json`). For Privacy Pools use
`--address 0xf241d57c6debae225c0f2e6ea1529373c9a9c9fb --event "Withdrawn(address,uint256,uint256,uint256)"`.
`find_withdrawals.py` needs `cast` (foundry) for the event topic; publicnode served `eth_getLogs` over a 9,000-block
window of recent blocks on 2026-12-13. READ rows are in `rows/sources.json` with their links; `build_table.py` derives
their Glamsterdam projections.

## 6. Hash exit (forge, then traces)

```
git clone https://github.com/hisoka-io/darkpool howl && git -C howl checkout b17ae056
(cd howl && pnpm install --frozen-lockfile)
bash glamsterdam/lab/hash-exit-forge.sh howl/packages/evm-contracts runs/hash-exit      # the suite as published
bash glamsterdam/lab/patch-hash-exit-dump.sh howl/packages/evm-contracts            # edits the clone (git checkout undoes)
bash glamsterdam/lab/hash-exit-dumps.sh howl/packages/evm-contracts                     # 16 forge runs, two chain ids
for c in 1 11155111; do
  python3 glamsterdam/hash_exit_state.py --dumps howl/packages/evm-contracts/evc-dump --chain $c \
    --out runs/hx-pre-$c/prestate.json.gz
done
python3 glamsterdam/itemize.py --rpc https://eth.drpc.org --accept-clients geth,reth,nethermind,ethrex \
  --prestate runs/hx-pre-1/prestate.json.gz --out runs/hx-mainnet
python3 glamsterdam/itemize.py --rpc https://rpc.sepolia.ethpandaops.io --accept-clients geth,reth,nethermind,ethrex \
  --prestate runs/hx-pre-11155111/prestate.json.gz --out runs/hx-sepolia
python3 glamsterdam/hash_exit_itemized.py --forge runs/hash-exit/hash-exit.json --osaka runs/hx-mainnet \
  --glam runs/hx-sepolia --out runs/hx-table
```
Needs forge 1.3.2 and solc 0.8.28 (set `FOUNDRY_SOLC` to its path, or let forge fetch it). The forge suite needs only
three paths of Howl and six npm packages, so a full checkout and `pnpm install` can be replaced by an export (an
independent re-run on 2026-12-13 took this route and gave the committed `hash-exit.json` byte for byte):
```
git clone --filter=blob:none --no-checkout https://github.com/hisoka-io/darkpool howl-git
mkdir -p howl && git -C howl-git archive b17ae056 -- packages/evm-contracts/contracts \
  packages/evm-contracts/test/invariant packages/evm-contracts/foundry.toml pnpm-lock.yaml | tar -x -C howl
mkdir -p npm-packs
for p in @openzeppelin/contracts@5.6.1 @openzeppelin/contracts-upgradeable@5.6.1 @uniswap/v3-periphery@1.4.4 \
         @uniswap/v3-core@1.0.1 @uniswap/lib@4.0.1-alpha @uniswap/v2-core@1.0.1; do
  n=${p%@*}; mkdir -p howl/packages/evm-contracts/node_modules/$n
  f=$(npm pack "$p" --pack-destination npm-packs | tail -1)
  echo "$p sha512-$(openssl dgst -sha512 -binary npm-packs/$f | base64 -w0)"   # compare with the integrity in pnpm-lock.yaml
  tar -xzf npm-packs/$f --strip-components=1 -C howl/packages/evm-contracts/node_modules/$n
done
```
Then run the commands above with `howl/packages/evm-contracts`. The patch adds a state
dump before each measured call, starts the suite's clock at 2027-02-01 (endpoints pick fork rules by block time) and
lets forge write under `evc-dump/`; without `EVC_HASH_EXIT_DUMP` the suite runs as published. `--accept-clients`
lists the clients whose traces equalled the full replays of section 3a; a trace from another client is taken again.
