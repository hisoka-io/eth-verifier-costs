# eth-verifier-costs

Re-runnable gas costs for privacy-pool verifiers and for 23 flows of one shielded pool (Howl), under Osaka
(mainnet's rules on 2026-12-13) and under Glamsterdam (EIP-2780, 7976, 7981, 8037, 8038, 7954), measured with read-only
`eth_simulateV1` and `debug_traceCall` on mainnet, Sepolia and Hoodi, with every request and response saved.

**Status:** research measurements taken on 2026-12-13, with the Hoodi rows re-run on 2026-12-16 under Hoodi's live
Glamsterdam rules (active since 2026-12-15 19:12:24 UTC, EIP-7773), every call pinned to Hoodi block 4,221,749. The
offline checks below rebuild the derived results from the saved requests and responses and check the README and
RESULTS figures against that data (RESULTS.md section 4 lists what they cover). Headline results below are MEASURED
unless tagged; method and limits in [RESULTS.md](RESULTS.md).

| Result | Value | Tag |
|---|---|---|
| Howl withdraw on a warm pool, Osaka to Glamsterdam | 1,003,007 to 1,205,031 gas (+20.1%) | MEASURED |
| Of that change: EIP-8037 state gas for 2 new slots, EIP-2780 base, regular execution | +195,840, -6,000, +12,100 (+84 gas from the calldata byte mix) | MEASURED, DERIVED |
| Howl UltraHonk verifier frame, Osaka against Glamsterdam | equal in 49 of 49 flows (withdraw: 673,039 under both) | MEASURED |
| Howl hash exit of an address on its test harness, depth 32, Osaka to Glamsterdam | 2,808,645 to 3,515,269 (+25.2%; 8 new slots, +783,360 state gas) | MEASURED, DERIVED |
| Howl deploy (31 transactions), Osaka to Glamsterdam | 70.2M to 489.5M gas (x6.97; 482.2M state gas) | MEASURED |
| Howl transactions where the EIP-7976 calldata floor sets gasUsed | 1 of 160 replayed on Sepolia and Hoodi: the governance "deploy queue schedule" (16,484 B; 1,069,976 = 15,000 + 64 x 16,484). The 23 flows of RESULTS.md section 2 (the 21 user flows, the governance batch execute and the 31-transaction deploy) all run above their floor | MEASURED, DERIVED |
| Howl withdraw statement as Groth16 on BLS12-381, verify() | 320,205 execution on all three networks | MEASURED |
| Howl transfer and withdraw as Spartan + WHIR, staged verify flow (verifier only) | 39,419,946 and 50,144,895 under Osaka; 39,743,760 and 50,474,025 under Glamsterdam | MEASURED |
| Tacit STARFISH per landed block on mainnet (4 transactions, up to block 26,621,173) | 20,459,200 to 20,492,390 (5 latest landings); 23.07M to 23.14M under EIP-7976 | MEASURED, DERIVED |
| Tornado Cash and Privacy Pools withdrawals on mainnet (blocks 26,612,024 to 26,621,023), whole transaction | 349,043 to 349,079 and 611,379 to 716,386 (5 each) | MEASURED |
| ZKsync Airbender v3 batch proof under EIP-7976 | 5,330,077 to 7,008,152: the floor binds | READ, DERIVED |
| Hoodi under live Glamsterdam rules against Sepolia, 160-transaction Howl replay | equal in 99 of 160 transactions; the other 61 differ by -228 to +144 gas, all from the calldata byte mix (same length, a different zero-byte mix at 12 gas per zero byte; execution equal) of chain-bound proofs, Safe owner signatures and deploy data; probes and verifier runs equal Sepolia's in 11 of 11 rows and 24 of 24 probes | MEASURED, DERIVED |
| Rule probes, 8 runs on 3 networks | 72 of 72 match the EIP formulas | MEASURED |

## Reproduce in three commands (offline, from saved data)

```
python3 -B -m unittest discover -s txcost -v     # 12 known-answer tests
bash scripts/check-saved.sh                       # every offline check over the saved requests and responses
bash scripts/plant-check.sh                       # 54 planted errors: each red, restored by sha256, green
```

Live re-runs (probes, the three replays, the per-flow traces, the verifier rows) and regenerating the Howl bundles
from source are in [REPRODUCE.md](REPRODUCE.md). Python 3.10 or newer, standard library only; `plant-check.sh` and
`check-saved.sh` also need `bash`, `sed` and `sha256sum`; the live replays in REPRODUCE.md also use `gzip`.

## What is here

- `txcost/`: gasUsed, calldata bytes and the floor-versus-execution split of any transaction hash, under the rules of
  its block, plus a projection onto Glamsterdam's calldata and base rules.
- `probes/`: nine one-call probes of a network's gas rules (base cost, calldata floor, 24 KiB and 64 KiB creates,
  fresh and existing SSTORE) and their derivations.
- `glamsterdam/`: Howl's own local rehearsal at the target chain id, exported as a transaction bundle and replayed on
  each network; each flow then traced alone from its rebuilt state, with the change itemized by EIP from the clients'
  own state-gas counters; the hash exit's gas from Howl's forge suite.
- `rows/`: the verifier-cost table, one entry per row with its scope, tag and source; verifiers called alone in a
  state override; a staged WHIR verify flow replayed by simulation; mainnet withdrawals picked from each pool's own
  event log; Tacit's landed blocks assembled from its contracts' own events.
- `scripts/`: the offline checks (each derived file rebuilt from its raw saved responses, each README and RESULTS
  number rendered from the data) and the planted-error harness.

## Builds on

The EIPs above (ethereum/EIPs, CC0); Howl (hisoka-io/darkpool, Apache-2.0) at `b17ae056`, its rehearsal scripts
and prover; the Hisoka Groth16 and WHIR labs' verifiers of the same statements; Tacit's source-verified contracts on
Sourcify; published figures from ZKsync (era-contracts), Tacit, ethereum/sol-whir-p3 and zerc20io/zkLeanVM;
on-chain receipts of RAILGUN, Privacy Pools (0xbow) and Tornado Cash; method ideas from EIP-7976's empirical
analysis, ethereum/glamsterdam-gas-invariants and PyraVim/glamcheck. Full list with licences: [SOURCES.md](SOURCES.md).

The Groth16 rows use verifiers from the companion lab noir-groth16-bls12-381, published at commit acee1e7
(https://github.com/hisoka-io/noir-groth16-bls12-381). The Spartan + WHIR rows use verifiers from the companion lab
howl-whir-evm, published as the folder `howl-whir-evm/` of hisoka-io/howl-research at commit f4122d2
(https://github.com/hisoka-io/howl-research/blob/f4122d2d7a7af3e5b0eb4f204768ccb4ebc98445/howl-whir-evm). The
Groth16/BLS12-381 row ships its verifier sources and proofs (`fixtures/groth16-bls12-381/`), from which
`rows/groth16_fixtures.py` rebuilds the measured bytecode and calldata byte for byte; they come from an earlier build
of the lab's generator, and the lab at acee1e7 reports 320,097 and 274,392 for its build at that commit (RESULTS.md
section 3). The Spartan + WHIR rows ship the two `eth_simulateV1` requests that an earlier development build of the WHIR
lab wrote with its `scripts/simulate.sh` (`fixtures/howl-whir-staged/`, sha256 in `SHA256SUMS`); they hold the
verifier's creation bytecode and the proof calldata. The lab at f4122d2 publishes the Solidity sources (`sol/`) and
reports 39,705,413 and 50,464,775 on Sepolia for its own proofs (Glamsterdam rules, against 39,743,760 and 50,474,025
here); each proof carries different hints (RESULTS.md section 3 gives both fixtures).

Licence: MIT OR Apache-2.0 ([LICENSE](LICENSE)). The Safe v1.4.1 runtime code inside `glamsterdam/bundles/` stays
under LGPL-3.0-only (texts and source pointer in [NOTICE](NOTICE)).
