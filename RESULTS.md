# RESULTS

Every number carries a tag: **MEASURED** (run here; command and saved request/response named), **DERIVED** (arithmetic
on measured or cited inputs, formula shown), **READ** (a project's own published figure, with link and date) or
**INFERRED** (reasoning). Measurements were taken on 2026-12-13 from 09:31 UTC through the 1151Z run (rows/results/20261213T1151Z-howl-whir-staged).
The Hoodi rows under live Glamsterdam rules were taken on 2026-12-16 from 03:04 to 03:26 UTC, every call pinned to Hoodi
block 4,221,749 (section 2c).

Rule names: "Osaka" is mainnet's rule set on 2026-12-13 (EIP-7623 calldata floor of 10 gas per token, 21,000 base,
EIP-7825 per-transaction cap); txcost calls this calldata rule set `prague` because Fusaka left it unchanged.
"Glamsterdam" is EIP-2780 (base cost decomposed: 15,000 for a call), EIP-7976 (floor of 64 gas per calldata byte),
EIP-7981, EIP-8037 (state gas, CPSB 1,530), EIP-8038 (state access) and EIP-7954 (64 KiB code). Sepolia runs
Glamsterdam since 2026-10-06 and Hoodi since 2026-12-15 19:12:24 UTC (EIP-7773; MEASURED: Hoodi block 4,221,749 carries
a `blockAccessListHash` on all three endpoints used); the mainnet row of EIP-7773's activation table is blank at
ethereum/EIPs 3af21509 (READ).

## 1. Rule probes (MEASURED, 72 of 72 match their derivation)

`probes/probe.py` sends nine minimal read-only `eth_simulateV1` calls; `probes/check.py` derives each expected gasUsed
from the EIP formulas. Saved under `probes/saved/`.

| Probe | Mainnet, Hoodi (Osaka, 2026-12-13) | Sepolia (Glamsterdam) | Derivation (DERIVED) |
|---|---:|---:|---|
| empty call | 21,000 | 15,000 | EIP-2780: 12,000 + 3,000 cold recipient |
| 1,000 non-zero calldata bytes | 61,000 | 79,000 | 21,000 + 10 x 4,000 tokens; 15,000 + 64 x 1,000 |
| 1,000 zero calldata bytes | 31,000 | 79,000 | 21,000 + 10 x 1,000; EIP-7976 prices zero bytes at 64 too |
| create, 24,576 B code | 4,971,740 | 37,817,028 | 200 per byte; EIP-8037 (120 + 24,576) x 1,530 state gas + 6 per word |
| create, 24,577 B code | refused (size limit) | 37,818,582 | EIP-170 limit 24,576; EIP-7954 limit 65,536 |
| create, 65,536 B code | refused (size limit) | 100,504,388 | fits Sepolia's ~200M block gas limit |
| create, 65,537 B code | refused | refused | above EIP-7954 |
| SSTORE 0 to 1, cold | 43,106 | 125,026 | 22,100; 2,100 + 10,000 + 64 x 1,530 (EIP-8037/8038) |
| SSTORE 2 to 1, cold | 26,006 | 27,106 | 5,000; 12,100 (EIP-8038) |

Hoodi was also probed through a second endpoint with the block stamped at its fork second (1797361944): all nine
probes match the Glamsterdam derivation, except that the 64 KiB create runs out of gas, as derived: it needs
100,504,388 and Hoodi's block gas limit is 60,000,000 (EIP-8037 bounds a transaction's gas by the block limit). So a
65,536-byte contract fits in one transaction on a network with a block gas limit above about 100.5M (DERIVED).

Hoodi under its live Glamsterdam rules, pinned to Hoodi block 4,221,749 (block gas limit 199,999,809, 2026-12-16), through
3 endpoints: 27 of 27 probes match the Glamsterdam derivation (publicnode, ethpandaops and drpc; each `summary.json` records the client that
answered), and every gasUsed is equal to Sepolia's in 24 of 24 (the eight
probes that run; the 65,537-byte create is refused on both). Hoodi's block gas limit is now about 200M, so the 64 KiB
create fits in one transaction there as well: 100,504,388, as on Sepolia. Saved: `probes/saved/20261216T0304Z-hoodi-glam-*`.

## 2. Howl per flow: Osaka against Glamsterdam (MEASURED)

Source: Howl (hisoka-io/darkpool, Apache-2.0) at `b17ae056`. Its own local rehearsal (`scripts/rehearse-local.sh`:
four Safes, two mock assets, deploy, every user and emergency flow, the wallet client's path, real proofs from the
prover, bb 5.3.0) was run on an anvil whose chain id is the target network's, because proofs and the genesis root bind
`block.chainid`. Every transaction was exported (`glamsterdam/bundles/`) and replayed in order with one read-only
`eth_simulateV1` call on the target's public endpoint, on top of its latest block, contracts created inside the
simulation. Full replays: 159 of 160 transactions status 1 on each network; the one exception is `revealFreeze`, which
needs a later block than its `commitFreeze` and shared an anvil second with it (section 5). `glamsterdam/check.py`
holds: EIP-2780 exactly -6,000 per call and -29,000 per create (28 creates of 31 deploy transactions), and the
execution change identical on Sepolia and Hoodi for 23 of 23 flows.

Columns: mainnet (Osaka, base block 26,620,746), Sepolia (Glamsterdam, live), Hoodi (Glamsterdam, live: the replay
pinned to Hoodi block 4,221,749 on 2026-12-16, `glamsterdam/results/20261216T0305Z-hoodi-live`; section 2c). The
2026-12-13 Hoodi run, with blocks stamped after the fork time on a Nethermind endpoint that applied the scheduled
rules, gave the same status and gasUsed for all 160 transactions. Results: `glamsterdam/results/20261213T1029Z-*`
and `20261216T0305Z-hoodi-live-table`.

| Flow | Calldata B | Mainnet | Sepolia | Hoodi | Change (DERIVED) | of which execution |
|---|---:|---:|---:|---:|---:|---:|
| deploy: 31 transactions (sum) | 320,943 | 70,211,453 | 489,530,566 | 489,530,578 | x6.97 | +420,149,125 |
| governance batch execute | 16,452 | 2,224,939 | 3,471,619 | 3,471,655 | +56.0% | +1,252,764 |
| deposit into a fresh pool (its opening deposit) | 8,260 | 1,026,374 | 1,485,518 | 1,485,482 | +44.7% | +465,168 |
| private transfer | 9,092 | 1,001,436 | 1,187,996 | 1,187,828 | +18.6% | +192,440 |
| withdraw | 8,868 | 993,832 | 1,276,348 | 1,276,264 | +28.4% | +288,360 |
| split | 8,964 | 954,857 | 1,060,465 | 1,060,513 | +11.1% | +111,620 |
| join | 8,772 | 1,029,430 | 1,296,750 | 1,296,822 | +26.0% | +273,260 |
| keystore register | 7,556 | 805,029 | 894,597 | 894,369 | +11.1% | +95,520 |
| deposit to a keystore account | 8,260 | 893,464 | 919,680 | 919,668 | +2.9% | +32,168 |
| keystore spend | 8,868 | 1,002,421 | 1,204,241 | 1,204,157 | +20.1% | +207,940 |
| Kage taker deposit | 8,260 | 998,064 | 1,126,852 | 1,126,936 | +12.9% | +134,788 |
| Kage maker deposit | 8,260 | 1,062,493 | 1,419,393 | 1,419,321 | +33.6% | +362,948 |
| Kage settleSwap | 12,580 | 1,307,697 | 1,508,961 | 1,509,033 | +15.4% | +207,240 |
| warm pool: deposit | 8,260 | 1,088,138 | 1,392,686 | 1,392,770 | +28.0% | +310,728 |
| warm pool: transfer | 9,092 | 962,035 | 1,067,655 | 1,067,691 | +11.0% | +111,620 |
| warm pool: split | 8,964 | 978,818 | 1,084,254 | 1,084,266 | +10.8% | +111,520 |
| warm pool: join | 8,772 | 941,523 | 1,127,563 | 1,127,455 | +19.8% | +192,040 |
| warm pool: withdraw | 8,868 | 1,003,007 | 1,205,031 | 1,205,055 | +20.1% | +207,940 |
| warm pool: register account | 7,556 | 804,681 | 894,093 | 894,105 | +11.1% | +95,520 |
| warm pool: deposit to the account | 8,260 | 899,044 | 932,004 | 932,028 | +3.7% | +38,984 |
| warm pool: withdraw from the account | 8,868 | 1,032,045 | 1,153,021 | 1,153,117 | +11.7% | +127,120 |

Percentages are Sepolia against mainnet. The full table, with the change split into EIP-2780 base, calldata byte-mix
gas between bundles (same length, different zero and non-zero bytes), EIP-7976 floor and execution, is
`glamsterdam/results/20261213T1029Z-full-table/per-flow.md` (the rows "posting escrow complete" and "keystore rotate
schedule" are there too).

What the split shows (DERIVED from the table):
- EIP-2780 lowers every call by 6,000 and every create by 29,000.
- EIP-7976's floor sets gasUsed for 1 of the 160 replayed transactions on Sepolia and on Hoodi (0 of 160 under Osaka's
  rules on mainnet): the governance "deploy queue schedule", 16,484 B, gasUsed 1,069,976 = 15,000 + 64 x 16,484
  (`itemize-sepolia` index 38, the trace reports the same gasUsed; MEASURED, floor DERIVED). It sets gasUsed for none of
  the 23 flows above (the 31-transaction deploy, the governance batch execute and 21 user flows): a Howl user flow
  carries about 7.6 to 12.6 KB, so its floor (15,000 + 64 per byte, about 0.5M to 0.8M) stays below its execution (0.8M
  to 1.5M), and the governance batch execute (16,452 B) has a floor of 1,067,928 against gasUsed 3,471,619. Section 2a
  itemizes the floor's effect on the regular-gas dimension.
- The rest is execution repricing, itemized by EIP in section 2a. It dominates every row; the opening deposit into a
  fresh pool and the deploy pay most, because they create state.
- Same state on separate endpoints (Sepolia's, and Hoodi's live run on ethpandaops and drpc), calldata of the same
  length with a different zero and non-zero byte mix (section 2c): identical execution change in 23 of 23 flows.

Mainnet against the rehearsal's own anvil (Prague hardfork, anvil 1.3.2 default): the difference equals the MODEXP
repricing in 77 of 77 traced calls (`check_itemized.py` check 7; `revealFreeze` excepted, section 5). A proof
verification makes three MODEXP calls (32-byte base, exponent and modulus; traced in section 2a), each priced 4,048
under Osaka's EIP-7883 and 1,349 under Prague's EIP-2565. So each of the 46 single-proof transactions costs
3 x (4,048 - 1,349) = 8,097 more on mainnet; the governance batch execute, whose three verifier frames make five
MODEXP calls, costs 5 x 2,699 = 13,495 more; the 30 traced calls with no MODEXP call cost the same on both, including
two whose only verifier frames use 1,039 gas (MEASURED; prices DERIVED from each call's input). Anvil-only gas figures
therefore read 2,699 low per MODEXP call.

Next milestone: a deploy with a public-network configuration (this deploy uses the rehearsal's local configuration).

## 2a. Howl per flow: the Glamsterdam change itemized by EIP (MEASURED and DERIVED)

Method: `glamsterdam/prestate.py` rebuilds each bundle's chain on a local anvil (160 of 160 transactions reproduce
their block, status and gasUsed exactly) and saves the whole state right before each of the 106 transactions of
interest (75 labelled flows and the 31 deploy transactions). `glamsterdam/itemize.py` then runs each transaction
alone with one read-only `debug_traceCall` (callTracer) on the public endpoint, with that state as overrides and the
rehearsal's block number and time. Each trace is batched with the client version and a probe that proves the block
overrides took effect. Glamsterdam clients report their own split: `stateGasUsed` (EIP-8037) and a regular counter.

Agreement (`glamsterdam/check_itemized.py`, MEASURED):
- A second rebuild of the Sepolia chain gives the same state before each transaction: 106 of 106 sha256 equal.
- Trace totals, rebuilt from the saved raw traces, equal the full `eth_simulateV1` replay (recomputed, not read from
  a stored flag): mainnet 77 of 78 calls, Sepolia 105 of 106 (the one miss is `revealFreeze`, which the replay ran in
  its commit's block; the trace runs it in its own later block).
- The client's regular counter equals EIP-8037's block execution gas with EIP-7778, max(gasUsed + refund - state gas,
  EIP-7976 floor): 106 of 106 on Sepolia, served by reth, Nethermind and ethrex. The floor sets the execution
  dimension for 27 (26 deploy transactions and the governance schedule, 16,484 B); it sets gasUsed for 1 (the
  governance schedule, 1,069,976 = 15,000 + 64 x 16,484).
- Every state gas figure is a whole number of state bytes at 1,530 gas each: 106 of 106.
- The proof verifier's own call frame costs the same under Osaka and Glamsterdam: 49 of 49 flows.

Columns: Osaka = mainnet trace (deploy: the replay, since the mainnet endpoint traces calls only); Glamsterdam = Sepolia
trace. Change = EIP-2780 base (DERIVED) + calldata byte-mix gas of the chain-bound bundles (DERIVED; same length,
different zero and non-zero bytes) + EIP-8037 state gas (MEASURED, client counter) + regular execution (DERIVED
remainder: EIP-8038 access, the regular part of EIP-8037's split of SSTORE and CREATE, and any other repricing). State
bytes = state gas / 1,530: 64 per new storage slot, 120 per new account plus the code bytes. Full table:
`glamsterdam/results/20261213T1111Z-itemized-table/`.

| Flow | Osaka | Glamsterdam | Change | EIP-2780 base | EIP-8037 state gas (state bytes) | Regular execution | Verifier frame (both rules) |
|---|---:|---:|---:|---:|---:|---:|---:|
| deploy: 31 transactions (sum) | 70,211,453 | 489,530,566 | +419,319,113 | -830,000 | +482,179,500 (315,150) | -62,030,375 | - |
| governance batch execute | 2,224,939 | 3,471,619 | +1,246,680 | -6,000 | +1,370,880 (896) | -118,116 | 803,132; 151,281 x 2 |
| deposit into a fresh pool | 1,026,374 | 1,485,518 | +459,144 | -6,000 | +489,600 (320) | -24,432 | 653,846 |
| private transfer | 1,001,436 | 1,187,996 | +186,560 | -6,000 | +195,840 (128) | -3,400 | 674,719 |
| withdraw | 993,832 | 1,276,348 | +282,516 | -6,000 | +293,760 (192) | -5,400 | 673,039 |
| split | 954,857 | 1,060,465 | +105,608 | -6,000 | +97,920 (64) | +13,700 | 673,879 |
| join | 1,029,430 | 1,296,750 | +267,320 | -6,000 | +293,760 (192) | -20,500 | 672,619 |
| keystore register | 805,029 | 894,597 | +89,568 | -6,000 | +97,920 (64) | -2,400 | 634,664 |
| keystore spend | 1,002,421 | 1,204,241 | +201,820 | -6,000 | +195,840 (128) | +12,100 | 673,039 |
| Kage maker deposit | 1,062,493 | 1,419,393 | +356,900 | -6,000 | +391,680 (256) | -28,732 | 653,846 |
| Kage settleSwap | 1,307,697 | 1,508,961 | +201,264 | -6,000 | +195,840 (128) | +11,400 | 803,132 |
| warm pool: deposit | 1,088,138 | 1,392,686 | +304,548 | -6,000 | +293,760 (192) | +16,968 | 653,846 |
| warm pool: transfer | 962,035 | 1,067,655 | +105,620 | -6,000 | +97,920 (64) | +13,700 | 674,719 |
| warm pool: withdraw | 1,003,007 | 1,205,031 | +202,024 | -6,000 | +195,840 (128) | +12,100 | 673,039 |

(The calldata byte-mix column, -180 to +156 gas per flow, is in the full table; rows not shown here are there too.)

What it shows:
- Under Glamsterdam, a Howl spend changes by its new storage slots: 97,920 gas of EIP-8037 state gas each (64 state
  bytes at 1,530), minus 6,000 from EIP-2780. The regular execution moves by -28,732 to +38,984 across the 21 user
  flows (the governance batch: -118,116).
- The UltraHonk verifier costs the same under both rule sets, flow by flow (634,664 to 674,719 for the seven user
  circuits; 803,132 and 151,281 for the frames in the governance batch and Kage settle). The Glamsterdam change sits
  in the pool's storage writes (DERIVED from the table).
- The deploy's +419.3M is state gas for code and accounts (315,150 state bytes, 482.2M) offset by -62.0M of regular
  gas, mostly the 200-per-byte code deposit that EIP-8037 moves into state gas (INFERRED from the probe prices).

## 2b. Howl hash exit: Osaka against Glamsterdam (MEASURED)

The hash exit runs on a test harness (`contracts/test/hash-exit/DarkPoolHashExitHarness.sol` at `b17ae056`), outside
the rehearsal. Two measurements, both from Howl's own forge suite (`test/invariant/HashExit.t.sol`, `test_gas_*`,
solc 0.8.28, forge 1.3.2):

1. The suite as published: it logs execution gas around the `hashExit` call and a transaction estimate (execution +
   21,000 + calldata gas). Saved: `glamsterdam/results/20261213T1129Z-hash-exit-forge/`; `hash_exit_table.py`
   re-checks each case's arithmetic, 9 of 9.
2. Each case as a real transaction: `glamsterdam/lab/patch-hash-exit-dump.sh` patches a copy so that, right before the
   measured call, forge writes its whole state (`vm.dumpState`, plus the code of the one linked library the dump leaves
   out) and the call itself; the clock starts at 2027-02-01 (the suite's setUp starts it at 1,000,000, and endpoints
   pick fork rules by block time). `hash_exit_state.py` and `itemize.py` then trace each call alone from that state,
   on mainnet (Osaka) and on Sepolia (Glamsterdam), as in section 2a. Saved:
   `glamsterdam/results/20261213T1142Z-hash-exit-*` and a second Sepolia client run `...1141Z-hash-exit-itemize-sepolia-geth`.

Checks (`hash_exit_itemized.py`, 8 of 8 cases): the client's regular counter equals max(gasUsed + refund - state gas,
floor); state gas is a whole number of state bytes; Nethermind and Geth give the same gasUsed and state gas; the
Osaka trace is at or above the suite's estimate (a real transaction starts cold: +37,894 to +52,422).

| Case | Calldata B | Suite estimate | Osaka | Glamsterdam | Change | EIP-2780 base | EIP-8037 state gas (state bytes) | Regular execution |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| key owner, exit of a new address, depth 20 | 3,780 | 2,354,361 | 2,406,783 | 3,113,503 | +706,720 | -6,000 | +783,360 (512) | -70,700 |
| key owner, exit of a new address, depth 32 | 4,164 | 2,758,259 | 2,808,645 | 3,515,269 | +706,624 | -6,000 | +783,360 (512) | -70,700 |
| same, scalar with 253 set bits | 4,164 | 3,199,847 | 3,250,113 | 3,956,761 | +706,648 | -6,000 | +783,360 (512) | -70,700 |
| key owner, later note of the address, depth 20 | 1,636 | 981,388 | 1,020,266 | 1,118,694 | +98,428 | -6,000 | +97,920 (64) | +6,484 |
| key owner, later note of the address, depth 32 | 2,020 | 1,384,264 | 1,422,158 | 1,520,586 | +98,428 | -6,000 | +97,920 (64) | +6,484 |
| keystore-account owner, exit of a new address, depth 20 | 3,780 | 2,388,006 | 2,440,339 | 3,147,071 | +706,732 | -6,000 | +783,360 (512) | -70,700 |
| keystore-account owner, exit of a new address, depth 32 | 4,164 | 2,792,000 | 2,842,285 | 3,548,945 | +706,660 | -6,000 | +783,360 (512) | -70,700 |
| group note, payout bound, depth 32 | 2,020 | 2,594,994 | 2,647,326 | 3,265,990 | +618,664 | -6,000 | +685,440 (448) | -60,800 |

(Change also includes a calldata byte difference of -36 to +72 gas between the two chains' dumps; full table in
`glamsterdam/results/20261213T1142Z-hash-exit-itemized-table/`.)

What it shows: an address's exit writes 8 new storage slots (512 state bytes, +783,360 state gas, +25.2% at depth
32); each later note of the same address writes 1 (+97,920, +6.9% at depth 32 and +9.6% at depth 20). The exit path
calls no precompiles (Grumpkin arithmetic in EVM code), so Osaka's precompile repricing does not apply (INFERRED from
the harness importing `GrumpkinNoPrecompile`). Scope: a test harness whose fixture funds the pool through a stub proof
verifier (the suite imports `StubVerifier`); the exit itself carries no proof.

## 2c. Hoodi under live Glamsterdam rules, against Sepolia (MEASURED and DERIVED)

Glamsterdam is live on Hoodi since 2026-12-15 19:12:24 UTC. On 2026-12-16 every Hoodi step of sections 1 to 3 ran
again with read-only calls, pinned to Hoodi block 4,221,749 (timestamp 1797390228, block gas limit 199,999,809, base
fee 635,837,002 wei, `blockAccessListHash` present; the staged WHIR runs save no head, and their simulated blocks sit on
the pinned block's hash and carry their own `blockAccessListHash`), each run's endpoint, block and time in its
`source.json`:

| Hoodi run (2026-12-16) | Endpoint | Saved under | Result |
|---|---|---|---|
| rule probes | publicnode, ethpandaops, drpc | `probes/saved/20261216T0304Z-hoodi-glam-*` | section 1 |
| full bundle replay | ethpandaops (load-balanced across clients) | `glamsterdam/results/20261216T0305Z-hoodi-live` | Hoodi column of section 2 |
| same replay, second endpoint | drpc (reports Geth/v10.0.0/drpc) | `glamsterdam/results/20261216T0307Z-hoodi-live-drpc` | equal to the first |
| per-flow traces | ethpandaops (Geth, Besu and reth served the traces) | `glamsterdam/results/20261216T0321Z-itemize-hoodi` | itemized table below |
| UltraHonk and Groth16 verifiers alone | publicnode | `rows/results/20261216T030[89]Z-*-hoodi` | Hoodi column of section 3 |
| staged WHIR flows | ethpandaops | `rows/results/20261216T0309Z-howl-whir-staged-hoodi` | Hoodi column of section 3 |

publicnode answered the 1.6 MB replay request with HTTP 503 ("Request body size limit reached"), so the replay ran on
the other two endpoints.

Results (MEASURED; checks in `glamsterdam/check.py`, `check_itemized.py`, `rows/verify_alone.py --check`,
`rows/whir_staged.py --check` and `scripts/check_docs.py`):
- Replay: 159 of 160 transactions status 1 (the known `revealFreeze`, section 5), equal to the 2026-12-13 Hoodi replay
  in 160 of 160 transactions (status and gasUsed), and the two endpoints agree in 160 of 160.
- Per-flow traces, itemized as in section 2a: every check of section 2a holds (106 of 106 regular counters and state
  bytes, 49 of 49 verifier frames equal under Osaka and Glamsterdam); trace totals equal the replay, Hoodi 105 of 106
  (the known `revealFreeze`). EIP-2780 base, EIP-8037 state gas, regular execution and verifier frames are identical
  to Sepolia's in 23 of 23 flows (`glamsterdam/results/20261216T0321Z-itemized-table-hoodi`).
- Verifier rows: the UltraHonk, Groth16 and staged WHIR runs on Hoodi equal Sepolia's in every field, 11 of 11 (gasUsed,
  calldata, intrinsic, execution, verdicts and, for WHIR, every transaction of the flow).

Hoodi against Sepolia, both under Glamsterdam, transaction by transaction over the 160-transaction replay: gasUsed equal
in 99 of 160; execution equal in 159 of 159 and the floor-bound transaction equal (1 of 1); the other 61 differ by
-228 to +144 gas, 12 gas per zero byte of difference. Why (DERIVED):
- Same gas where the calls are the same: the probes, the verifier rows (code by state override, same calldata) and the
  staged WHIR flows send the same bytes on both networks, so Hoodi's figures equal Sepolia's exactly.
- Calldata byte mix: each network has its own bundle, recorded with its own chain id. The two bundles carry the same
  transactions at the same calldata length (160 of 160): 85 identical, 75 with different bytes (13 of them with the same
  number of zero bytes). Of the 61 whose gasUsed differs, 46 are calls to Howl's pool, keystore and Kage contracts that
  carry proofs bound to `block.chainid`; 13 are Safe `execTransaction` calls whose arguments match up to the owner
  signatures, and only the signatures differ (transactions 37, 84, 90, 91, 92, 96, 98, 99, 100, 120, 140, 141, 142; a
  Safe owner signs an EIP-712 domain that holds the chain id, INFERRED); 1 is a Safe `execTransaction` whose Timelock
  batch and signatures differ (transaction 39, the governance deploy-queue execute); 1 is a deploy create whose creation
  data differs in bytes 1,364 to 1,427 of 1,648 (transaction 24). Standard calldata gas stays at 4 per zero byte and 16
  per non-zero byte (EIP-2028) inside Glamsterdam's intrinsic gas, so a transaction moves by 12 gas per zero byte of
  difference. The EIP-7976 floor (64 per byte) depends on length only, so the one floor-bound transaction (the
  governance schedule, 1,069,976) is equal on both. Per flow (section 2) this is the only difference: Hoodi minus
  Sepolia equals the byte-mix difference in 23 of 23 flows (-228 to +96 gas), and the execution change is identical
  (`check.py` check 3).
- State: each replay creates its own fresh pool inside the simulation, so the pool's state is the bundle's own on both
  networks. Addresses the rehearsal creates that already hold something on the target are emptied first (Sepolia 31,
  Hoodi 6), which leaves the same empty accounts; the canonical Safe stack matches on both (0 overridden).
- Block parameters: Hoodi's base fee (635,837,002 wei) and Sepolia's (12 wei) set no gas, and the per-call gas limit
  (150M at Hoodi's new 200M block limit, 59,999,999 under the 60M limit of 2026-12-13) leaves gasUsed unchanged: the
  2026-12-13 and 2026-12-16 Hoodi replays agree in all 160 transactions.

## 3. Verifier costs (`rows/TABLE.md`, built by `rows/build_table.py`)

| Row | Proof system | Scope | Tag | Calldata B | Osaka | Glamsterdam | Glamsterdam on Hoodi |
|---|---|---|---|---:|---:|---:|---:|
| Howl withdraw | UltraHonk ZK over BN254, bb 5.3.0 optimized verifier | one withdraw on a warm pool, whole transaction | MEASURED | 8,868 | 1,003,007 | 1,205,031 | 1,205,055 |
| Howl transfer | same | one private transfer on a warm pool, whole transaction | MEASURED | 9,092 | 962,035 | 1,067,655 | 1,067,691 |
| Howl withdraw verifier | same | verify() alone; 673,039 execution | MEASURED | 8,708 | 824,799 | 818,799 | 818,799 |
| Howl transfer verifier | same | verify() alone; 674,719 execution | MEASURED | 8,964 | 831,199 | 825,199 | 825,199 |
| Howl withdraw as Groth16 | Groth16 over BLS12-381 via EIP-2537 | verify() alone; 320,205 execution | MEASURED | 1,220 | 355,481 | 349,481 | 349,481 |
| Howl deposit as Groth16 | same | verify() alone; 274,500 execution | MEASURED | 1,028 | 308,156 | 302,156 | 302,156 |
| RAILGUN unshield | Groth16 over BN254 | one mainnet transaction, whole transaction | MEASURED | 1,476 | 1,132,300 | 1,126,300 (DERIVED) | - |
| Privacy Pools withdrawal | Groth16 over BN254 | 5 latest mainnet withdrawals up to block 26,621,023, whole transaction | MEASURED | 772 to 2,692 | 611,379 to 716,386 | 605,379 to 710,386 (DERIVED) | - |
| Tornado Cash withdrawal (1 ETH) | Groth16 over BN254 | 5 latest mainnet withdrawals up to block 26,621,023, whole transaction | MEASURED | 548 | 349,043 to 349,079 | 343,043 to 343,079 (DERIVED) | - |
| Howl transfer as Spartan + WHIR | Spartan + WHIR over BN254 Fr, staged verify-and-record | proof tx, 2 stage tx and a final verify() call; verifier only | MEASURED | 115,460 | 39,419,946 | 39,743,760 | 39,743,760 |
| Howl withdraw as Spartan + WHIR | same | proof tx, 3 stage tx and a final verify() call; verifier only | MEASURED | 115,172 | 50,144,895 | 50,474,025 | 50,474,025 |
| Tacit STARFISH, landed block | Ziren hash-based STARK leg plus SP1 leg | 5 latest mainnet landings up to block 26,621,173, 4 transactions each | MEASURED | 236,112 to 237,200 | 20,459,200 to 20,492,390 | 23,066,517 to 23,138,758 (DERIVED) | - |
| Tacit STARFISH | same | per block, four transactions | READ | - | 20.5M to 20.7M | - | - |
| ZKsync Airbender v3 | GKR + WHIR | per batch proof, verify and record | READ | 109,268 | 5,330,077 | 7,008,152 (DERIVED) | - |
| sol-whir-p3 KoalaBear quintic | WHIR | one verification, dense proof | READ | 54,660 | 2,972,399 | 3,513,240 (DERIVED) | - |
| sol-whir-p3 LeanVM terminal | WHIR, Keccak | one verification | READ | 99,044 | 10,666,368 | 10,660,368 (DERIVED) | - |
| zkLeanVM terminal | leanVM, Keccak terminal | one terminal proof transaction | READ | ~102 KB | ~8.0M | - | - |

Glamsterdam = Sepolia (2026-12-13); Glamsterdam on Hoodi = Hoodi's live rules, pinned to Hoodi block 4,221,749
(2026-12-16, section 2c); a dash marks a mainnet transaction or a published figure, which have no Hoodi run.

Notes per row:
- Howl transaction rows: section 2. Howl verifier rows: `rows/verify_alone.py` places each verifier's runtime code
  (taken from the rebuilt rehearsal state) in a state override and calls verify() with the exact calldata DarkPool
  sent it in the traced flow (`fixtures/howl-ultrahonk/`, extracted by `rows/extract_howl_verify.py`). Seven circuits
  on three networks: honest proof returns true and a flipped last byte is rejected, 21 of 21; the execution equals the
  verifier's frame inside the flow, 21 of 21 (deposit 653,846, transfer 674,719, withdraw 673,039, split 673,879, join
  672,619, keystore register 634,664, posting 653,426). Glamsterdam changes only the base: 824,799 - 6,000 = 818,799.
- The Groth16 rows run the verifier only, in a state override, honest proof returns true and a
  proof with its last byte flipped returns false on all three networks; their keys come from a single-party
  circuit-specific setup that the lab's nbls draws from the OS random source, so they are measurement keys only (no
  ceremony). Sepolia's 349,481 equals 15,000 + 14,276 calldata + 320,205 execution. The verifier sources and
  proofs ship in `fixtures/groth16-bls12-381/` (`src/`, `proofs/`); `rows/groth16_fixtures.py` rebuilds the calldata
  from the proofs offline and, given solc 0.8.30, the runtime bytecode from the sources, both byte for byte.
  These fixtures come from an earlier build of the lab's generator and circuit port (46,172 and 10,444 R1CS
  constraints, READ from the lab's internal build record of that port at Howl commit cb4a614). The lab repository
  noir-groth16-bls12-381, published at commit acee1e7 (https://github.com/hisoka-io/noir-groth16-bls12-381), with
  the rebuilt port's 46,170 and 10,442 constraints and its generator at that commit, reports 320,097 and 274,392
  execution (READ, its RESULTS.md section 2, lines 101 and 102,
  https://github.com/hisoka-io/noir-groth16-bls12-381/blob/acee1e77ba37ffa7e26e27d06a882894ace4e2a6/RESULTS.md#L101-L102),
  108 gas below this repository's 320,205 and 274,500 in both rows. Its generator also changed the SPDX header of the
  emitted verifiers from Apache-2.0 (these fixtures) to MIT OR Apache-2.0 (READ, its nbls/src/solidity.rs line 82).
- RAILGUN: txcost on the receipt of `0xa1043fe5...1dcbb` (block 26,598,381): 1,132,300 = 35,424 intrinsic + 1,096,876
  execution; floor 57,060 does not bind. Its Glamsterdam figure holds execution constant, so it shows only the base and
  calldata change; storage writes would add EIP-8037 state gas as they do for Howl's flows.
- Privacy Pools (0xbow, ETH pool `0xf241d57c...c9fb`, address from its own deployments page) and Tornado Cash (1 ETH
  instance `0x47CE0C6e...2936`, address from tornado-cli's config): `rows/find_withdrawals.py` reads each pool's own
  withdrawal event log over blocks 26,612,024 to 26,621,023 (one saved `eth_getLogs` call) and takes the 5 latest
  transactions; txcost re-derives each from its saved receipt. Tornado: execution 321,495 in 5 of 5, intrinsic 27,548
  to 27,584. Privacy Pools: execution 581,039 to 674,970 (one of the five carries 2,692 B of calldata, the others 772 B).
  The floor binds in 0 of 10. Their Glamsterdam figures hold execution constant like RAILGUN's; each withdrawal
  writes at least one new nullifier slot, which EIP-8037 prices at 97,920 state gas (INFERRED from section 2a).
- ZKsync Airbender v3: READ from era-contracts PR 2760 ("3,569,921 execution + 1,739,156 calldata + 21,000", 109,268
  B). DERIVED: 1,739,156 fixes 761 zero bytes; under EIP-7976 the floor is 15,000 + 64 x 109,268 = 7,008,152, above
  15,000 + 1,739,156 + 3,569,921 = 5,324,077, so the floor binds and sets the cost (+31.5%).
- sol-whir-p3: READ from its README (anvil receipts, Prague target, execution = transaction - 21,000 - calldata gas).
  DERIVED: for the quintic row the EIP-7976 floor (15,000 + 64 x 54,660 = 3,513,240) binds (+18.2%); for the LeanVM
  terminal it does not (floor 6,353,816 below 10,660,368). Its runtime of 62,623 B is above EIP-170 and inside EIP-7954.
- Howl as Spartan + WHIR (the Howl statement proved with ProveKit and verified in Solidity by the Hisoka WHIR lab,
  howl-whir-evm, published as the folder `howl-whir-evm/` of hisoka-io/howl-research at commit f4122d2,
  https://github.com/hisoka-io/howl-research/blob/f4122d2d7a7af3e5b0eb4f204768ccb4ebc98445/howl-whir-evm; the two
  flows that an earlier development build of its `scripts/simulate.sh` saved, `fixtures/howl-whir-staged/`, sha256
  in `SHA256SUMS`):
  `rows/whir_staged.py` replays each saved flow with read-only `eth_simulateV1` on top of each network's latest block.
  The openings contract and the staged verifier are created inside the simulation; the matrix data contracts ride as
  code overrides and their one-time creation is outside this row. Every call keeps its data byte for byte; the
  runner pins the sender's nonce and balance, sets fees from the head, and under Osaka rules caps each call at
  EIP-7825's 2^24 gas (every stage fits: the largest, a withdraw stage, uses 16,392,686). The flow ends in verify()
  returning true on all three networks, 6 of 6, and the same flow with one proof byte flipped ends in a revert of
  the proof transaction and verify() returning false, 6 of 6 (MEASURED, `rows/results/20261213T1151Z-howl-whir-staged`).
  Mainnet and Hoodi (both Osaka on 2026-12-13) agree to the gas. Sepolia (Glamsterdam) adds 323,814 to the transfer
  flow and 329,130 to the withdraw flow (DERIVED); the final verify() call costs exactly its calldata floor under both
  rules (54,390 and 78,744 for the transfer), which the offline check asserts. The one-time creates of the two
  contracts cost 8,349,072 under Osaka and 58,854,332 under Glamsterdam for the transfer (EIP-8037 code deposit;
  MEASURED here on the earlier build's init code). The lab at f4122d2 reports 5,120,972 and 3,235,851 under Osaka and
  36,576,218 and 22,333,751 under Glamsterdam for the two transfer creates of its published build (READ,
  howl-whir-evm/RESULTS.md lines 100 to 101 at f4122d2).
  These sums include the final verify() call. The two repositories use different proof fixtures: this row replays
  the earlier build's proofs (transfer request sha256 929298ddfd02..., withdraw 9e141d5ec3b1...; proof transaction
  115,460 and 115,172 B), where open and stages total 39,665,016 and 50,411,665 and verify() adds 78,744 and 62,360
  (DERIVED: 39,743,760 and 50,474,025, equal to this row's Glamsterdam figures). howl-whir-evm at f4122d2 reports
  39,705,413 and 50,464,775 including the verify call for its clone A proofs (READ, howl-whir-evm/RESULTS.md lines 59
  to 66, Sepolia block 12,337,038; proof transaction 114,820 and 114,436 B), and records 50,474,025 for an
  earlier-build withdraw proof that packs as this one does (READ, the same file, lines 77 to 81). Each fresh proof
  carries different hints, so the flow total moves by proof; full sha256 values in `SOURCES.md`.
- Tacit STARFISH, landed block: `rows/tacit_blocks.py` reads the TacitBlocksV2 contract's `Landed` events and the
  terminal verifier contract's `StateRecorded` and `StatementVerified` events over blocks 26,612,174 to 26,621,173
  (two saved `eth_getLogs` calls; contract addresses and ABIs from their source-verified Sourcify entries, read
  2026-12-13). A landed block is the `begin` and two `step` transactions that verify its statement on the terminal
  verifier, then `land` on the pool. For each of the 5 latest landings: exactly one `StatementVerified` since the
  previous landing, every `StateRecorded` in the group carries the same statement, and the land transaction passes
  that statement to the terminal verifier in its call trace (`debug_traceTransaction`, saved), 5 of 5. txcost then
  re-derives each transaction from its saved receipt: settle 19,974,937 to 19,995,643 and land 467,059 to 496,747,
  totals 20,459,200 to 20,492,390 (MEASURED), in line with the project's published 20.5M to 20.7M (READ). The earlier
  `step` of each pair is floor-bound under Osaka (EIP-7623), 5 of 5 blocks. Under EIP-7976 the floor binds on both
  `step` transactions (for example 15,000 + 64 x 75,300 = 4,834,200 against 2,999,670 under Osaka), so the Glamsterdam
  figure is +2.60M to +2.67M per block (+12.7% to +13.0%, DERIVED, execution held; EIP-8037 state gas for the
  verifier's stored state comes on top and needs a simulation, the next milestone for this row).
- Tacit (READ row): its documentation states about 20M to settle the Ziren proof and 0.47M to 0.67M to land, measured
  on mainnet by the project.
- zkLeanVM: READ from its README ("~102 KB / ~8.0M tx gas, of which the verifier executes ~6.5M"); its Glamsterdam
  projection follows once the project states the zero-byte share of that calldata.

Next milestone for the table: EIP-8037 state gas for the Tacit settlement steps (a simulation of the terminal
verifier's writes).

## 4. txcost

`txcost/txcost.py` reads a transaction and its receipt, picks the rule set by the block's timestamp, recomputes
intrinsic gas and the floor, refuses a receipt that sits below either (wrong rule or formula), and splits gasUsed
into intrinsic and execution (or bounds execution when the floor binds). Known-answer tests: 12 of 12 (synthetic
probe vectors, the ZKsync PR 2760 split, and two saved mainnet receipts). `scripts/plant-check.sh` plants 54 errors:
wrong constants or formulas across txcost, the probe checker, the per-flow check, the itemization checks (including
the MODEXP pricing), the hash exit parser and table, the staged WHIR runner and the Tacit grouping; edits to the raw
saved responses alone (replay, probe, verifier-alone and trace counters), to a derived row and a stored flag, an
out-of-gas hash exit trace, a dropped event-log entry, wrong numbers in the derived Markdown tables, README and
RESULTS, and, for the live Hoodi rows, edits to their raw replay, probe, verifier, WHIR and trace responses, a second
endpoint's replay that no longer equals the first, a Hoodi transaction that moves beyond the calldata byte mix, a Hoodi
transaction with a different calldata length, a run off the pinned block, staged WHIR blocks off the pinned head
or without a block access list hash, a wrong Safe-signature transaction list, and a wrong Hoodi cell in
`rows/TABLE.md` and RESULTS. 54 of 54 turn their checks red, and each restore is byte-identical by sha256 and green (MEASURED). The harness
also refuses a plant that leaves its files unchanged.

`scripts/check-saved.sh` rebuilds every derived file from its raw saved requests and responses (replays, probe
summaries, itemized traces, verifier-alone rows, the withdrawal selection and block range) and every derived table,
and `scripts/check_docs.py` renders each table row and headline number of README and RESULTS from the data and
requires it verbatim.

## 5. Method limits

- Block layout: anvil mined several blocks in one second; `eth_simulateV1` needs increasing times, so same-second
  blocks run as one simulated block with contiguous numbers and anvil's exact timestamps (proofs bind root times, and
  the 7-day Timelock warp lands on the exact second). Effect seen: `revealFreeze` (needs a later block than its
  commit) reverts in the full replay; 159 of 160 hold.
- State: the replay empties any address the rehearsal created that already holds code, a nonce or a balance on the
  target (mainnet 16, Sepolia 31, Hoodi 6 of 37, in the full 160-transaction replays), and gives each sender its
  rehearsal nonce, a balance and no code.
- Endpoints: the 1.6 MB request of a full replay needs an endpoint that accepts it (REPRODUCE.md lists the ones
  used).
- Itemization overrides: a code override on a precompile address replaces the precompile in go-ethereum and ethrex,
  so `itemize.py` leaves empty accounts below 0x10000 out of the overrides (the anvil state lists 0x01, 0x05 to 0x08 as
  touched). Addresses the transaction creates are emptied as in the replay. Load-balanced endpoints rotate between
  clients; a trace whose total differs from the replay is traced again (up to 6 times), and every earlier attempt is
  kept in `itemized.json`. The mainnet endpoint traces calls only, so the deploy's Osaka figure comes from the replay.
- Hoodi itemization: on 2026-12-13 the Hoodi endpoint's trace applied Osaka rules regardless of the overridden block
  time; the live traces of 2026-12-16 (section 2c) apply Glamsterdam rules and pass every check of section 2a.
- Hoodi traces: the rehearsal state rides in full as overrides, so the pinned block backs only the accounts outside
  it.
