#!/usr/bin/env python3
"""Ties the numbers in README.md, RESULTS.md and REPRODUCE.md to the committed data: no network, exit 0 only when all hold.

Each table row and headline figure below is rendered from the JSON tables and raw saved files, in the documents'
own wording, and must appear verbatim in its document (line wrapping ignored). A number edited in a document, or a
data change the documents do not follow, leaves a rendered snippet unmatched and fails the check.

Usage: scripts/check_docs.py
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import os
import re
import sys
import unittest
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "glamsterdam"))
sys.path.insert(0, os.path.join(ROOT, "txcost"))
from check_itemized import modexp_frames  # noqa: E402
from itemize_table import COST_PER_STATE_BYTE  # noqa: E402
from txcost import FLOOR_PER_BYTE_7976  # noqa: E402

_spec = importlib.util.spec_from_file_location("probe_check", os.path.join(ROOT, "probes", "check.py"))
probe_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(probe_check)

R = os.path.join(ROOT, "glamsterdam", "results")
FULL = {n: f"20261213T1029Z-{n}-full" for n in ("mainnet", "sepolia", "hoodi")}
PER_FLOW = "20261213T1029Z-full-table"
ITEMIZED = "20261213T1111Z-itemized-table"
ITEMIZE_OSAKA = "20261213T1111Z-itemize-mainnet"
ITEMIZE_GLAM = "20261213T1111Z-itemize-sepolia"
HASH_EXIT = "20261213T1142Z-hash-exit-itemized-table"
# Hoodi under its live Glamsterdam rules (2026-12-16), every live call pinned to one block.
HOODI_BLOCK = 4_221_749
HOODI_LIVE = "20261216T0305Z-hoodi-live"
HOODI_LIVE_2 = "20261216T0307Z-hoodi-live-drpc"
HOODI_TABLE = "20261216T0305Z-hoodi-live-table"
HOODI_ITEMIZE = "20261216T0321Z-itemize-hoodi"
HOODI_ITEMIZED = "20261216T0321Z-itemized-table-hoodi"
HOODI_PROBES = [os.path.join(ROOT, "probes", "saved", f"20261216T0304Z-hoodi-glam-{n}")
                for n in ("publicnode", "ethpandaops", "drpc")]
HOODI_ROWS = {"ultrahonk": ("rows/results/20261216T0308Z-howl-ultrahonk-hoodi", "rows/results/20261213T1121Z-howl-ultrahonk"),
              "groth16": ("rows/results/20261216T0309Z-groth16-bls12-381-hoodi",
                          "rows/results/20261213T1127Z-groth16-bls12-381"),
              "whir": ("rows/results/20261216T0309Z-howl-whir-staged-hoodi", "rows/results/20261213T1151Z-howl-whir-staged")}
PROBE_DIRS = sorted(os.path.join(ROOT, "probes", "saved", d) for d in os.listdir(os.path.join(ROOT, "probes", "saved")))
STATE_BYTES_PER_SLOT = 64
REVEAL = "flows: revealFreeze (any sender)"

# Document labels for the data's flow names; a flow absent here is shown under its own name.
FLOW_LABELS = {
    "deploy: 31 deploy.ts transactions (sum)": "deploy: 31 transactions (sum)",
    "governance batch execute (Gov Safe -> Timelock)": "governance batch execute",
    "keystore spend (withdraw by a keystore account)": "keystore spend",
}
SECTION2_LABELS = {**FLOW_LABELS, "deposit": "deposit into a fresh pool (its opening deposit)"}
SECTION2A_LABELS = {**FLOW_LABELS, "deposit": "deposit into a fresh pool"}
SECTION2A_SHOWN = {"deploy: 31 deploy.ts transactions (sum)", "governance batch execute (Gov Safe -> Timelock)",
                   "deposit", "private transfer", "withdraw", "split", "join", "keystore register",
                   "keystore spend (withdraw by a keystore account)", "Kage maker deposit", "Kage settleSwap",
                   "warm pool, client: deposit", "warm pool, client: transfer", "warm pool, client: withdraw"}
HASH_EXIT_LABELS = {"key owner, exit of a new address, scalar with 253 set bits, depth 32":
                    "same, scalar with 253 set bits"}
SECTION3_LABELS = {
    "howl-ultrahonk-withdraw": "Howl withdraw", "howl-ultrahonk-transfer": "Howl transfer",
    "howl-ultrahonk-withdraw-verify": "Howl withdraw verifier", "howl-ultrahonk-transfer-verify": "Howl transfer verifier",
    "groth16-bls12-381-withdraw": "Howl withdraw as Groth16", "groth16-bls12-381-deposit": "Howl deposit as Groth16",
    "railgun-unshield": "RAILGUN unshield", "privacy-pools-withdraw": "Privacy Pools withdrawal",
    "tornado-withdraw-1eth": "Tornado Cash withdrawal (1 ETH)",
    "howl-whir-staged-transfer": "Howl transfer as Spartan + WHIR",
    "howl-whir-staged-withdraw": "Howl withdraw as Spartan + WHIR",
    "tacit-starfish-mainnet": "Tacit STARFISH, landed block", "tacit-starfish": "Tacit STARFISH",
    "zksync-airbender-v3": "ZKsync Airbender v3", "sol-whir-p3-koalabear-quintic": "sol-whir-p3 KoalaBear quintic",
    "sol-whir-p3-leanvm-terminal": "sol-whir-p3 LeanVM terminal", "zkleanvm-terminal": "zkLeanVM terminal",
}


def load(*parts: str) -> dict:
    p = os.path.join(*parts)
    if p.endswith(".gz"):
        with gzip.open(p, "rt") as f:
            return json.load(f)
    with open(p) as f:
        return json.load(f)


def label(flow: str, labels: dict) -> str:
    return labels.get(flow, flow.replace("warm pool, client: ", "warm pool: "))


def pct(new: int, old: int) -> str:
    return f"{(new / old - 1) * 100:+.1f}%"


def cell(v) -> str:
    return f"{v:,}" if isinstance(v, int) else (v if v is not None else "-")


def frames(values: list[int]) -> str:
    if not values:
        return "-"
    return "; ".join(f"{v:,}" + (f" x {n}" if n > 1 else "") for v, n in Counter(values).items())


def snippets() -> list[tuple[str, str, str]]:
    """(document, snippet, where the numbers come from)."""
    out: list[tuple[str, str, str]] = []

    def want(doc: str, text: str, src: str) -> None:
        out.append((doc, text, src))

    pf = load(R, PER_FLOW, "per-flow.json")["rows"]
    by_flow = {r["flow"]: r for r in pf}
    live = {r["flow"]: r for r in load(R, HOODI_TABLE, "per-flow.json")["rows"]}
    for r in pf:
        if r["flow"] in ("keystore rotate schedule", "posting escrow complete"):
            continue
        change = f"x{r['sepolia'] / r['mainnet']:.2f}" if r["flow"].startswith("deploy") else pct(r["sepolia"], r["mainnet"])
        want("RESULTS.md", f"| {label(r['flow'], SECTION2_LABELS)} | {r['calldataBytes']:,} | {r['mainnet']:,} | "
             f"{r['sepolia']:,} | {live[r['flow']]['hoodi']:,} | {change} | {r['delta_sepolia']['execution']:+,} |",
             f"{PER_FLOW}/per-flow.json, {HOODI_TABLE}/per-flow.json")
    want("README.md", f"and for {len(pf)} flows of one shielded pool (Howl)", "per-flow.json")

    it = load(R, ITEMIZED, "itemized.json")["rows"]
    for r in it:
        if r["flow"] not in SECTION2A_SHOWN:
            continue
        want("RESULTS.md", f"| {label(r['flow'], SECTION2A_LABELS)} | {r['osaka']:,} | {r['glamsterdam']:,} | "
             f"{r['delta']:+,} | {r['base_2780']:+,} | {r['state_8037']:+,} ({int(r['stateBytes']):,}) | "
             f"{r['regular']:+,} | {frames(r['verifierGlamsterdam'])} |", f"{ITEMIZED}/itemized.json")
    mix = [r["calldata_mix_gas"] for r in it]
    want("RESULTS.md", f"(The calldata byte-mix column, {min(mix):+,} to {max(mix):+,} gas per flow,", "itemized.json")
    ww = next(r for r in it if r["flow"] == "warm pool, client: withdraw")
    w_pf = by_flow["warm pool, client: withdraw"]
    want("README.md", f"| Howl withdraw on a warm pool, Osaka to Glamsterdam | {w_pf['mainnet']:,} to {w_pf['sepolia']:,} "
         f"gas ({pct(w_pf['sepolia'], w_pf['mainnet'])}) |", "per-flow.json")
    want("README.md", f"EIP-8037 state gas for {int(ww['stateBytes']) // STATE_BYTES_PER_SLOT} new slots, EIP-2780 base, "
         f"regular execution | {ww['state_8037']:+,}, {ww['base_2780']:+,}, {ww['regular']:+,} "
         f"({ww['calldata_mix_gas']:+,} gas from the calldata byte mix) |", "itemized.json")
    osk, glm = load(R, ITEMIZE_OSAKA, "itemized.json")["rows"], load(R, ITEMIZE_GLAM, "itemized.json")["rows"]
    o_by = {r["index"]: r for r in osk}
    pairs = [(o_by[g["index"]], g) for g in glm if g["index"] in o_by and g["verifierCalls"]]
    equal = sum(1 for o, g in pairs if [v["gasUsed"] for v in o["verifierCalls"]] == [v["gasUsed"] for v in g["verifierCalls"]])
    want("README.md", f"equal in {equal} of {len(pairs)} flows (withdraw: {frames(ww['verifierGlamsterdam'])} under both)",
         "itemize runs")
    want("RESULTS.md", f"under Osaka and Glamsterdam: {equal} of {len(pairs)} flows", "itemize runs")
    deploy = next(r for r in it if r["flow"].startswith("deploy"))
    want("README.md", f"| Howl deploy ({deploy['transactions']} transactions), Osaka to Glamsterdam | "
         f"{deploy['osaka'] / 1e6:.1f}M to {deploy['glamsterdam'] / 1e6:.1f}M gas (x{deploy['glamsterdam'] / deploy['osaka']:.2f}; "
         f"{deploy['state_8037'] / 1e6:.1f}M state gas) |", "itemized.json")

    replays = {n: load(R, d, "replay.json") for n, d in FULL.items()}
    for net, run in (("mainnet", osk), ("Sepolia", glm)):
        rp = replays["mainnet" if net == "mainnet" else "sepolia"]["rows"]
        ok = sum(1 for r in run if rp[r["index"]]["gasUsed"] == r["gasUsed"])
        want("RESULTS.md", f"{net} {ok} of {len(run)}", "itemize runs against the replays")
    status = {(rp["statusOk"], rp["transactions"]) for rp in replays.values()}
    ok, n_tx = status.pop() if len(status) == 1 else (None, None)
    want("RESULTS.md", f"{ok} of {n_tx} transactions status 1 on each network", "replay.json")
    want("RESULTS.md", f"{ok} of {n_tx} hold", "replay.json")
    floored = {n: [(i, r) for i, r in enumerate(rp["rows"]) if r["split"]["floor_binds"]] for n, rp in replays.items()}
    sched = floored["sepolia"]
    flow_floor = sum(1 for r in pf for n in ("sepolia", "hoodi") if r[f"floorBinds_{n}"])
    key = lambda xs: [(i, r["calldataBytes"], r["gasUsed"], r["split"]["floor"]) for i, r in xs]
    if len(sched) != 1 or key(sched) != key(floored["hoodi"]) or floored["mainnet"] or flow_floor:
        want("README.md", "the set of floor-bound transactions changed", "replay.json")
    else:
        idx, tx = sched[0]
        n_tx = len(replays["sepolia"]["rows"])
        name = tx["label"].split(": ", 1)[1].split(" (")[0]
        base = tx["split"]["floor"] - FLOOR_PER_BYTE_7976 * tx["calldataBytes"]
        itemized_gas = next(r["gasUsed"] for r in glm if r["index"] == idx)
        if itemized_gas != tx["gasUsed"]:
            want("RESULTS.md", "the itemized trace of the floor-bound transaction differs from its replay", "itemize runs")
        above = all(r["gasUsed"] > r["split"]["floor"] for n, rp in replays.items()
                    for i, r in enumerate(rp["rows"]) if (n, i) != ("sepolia", idx) and (n, i) != ("hoodi", idx))
        gov = next(r for r in replays["sepolia"]["rows"] if r["label"] == "flows: deploy queue execute (Gov Safe -> Timelock)")
        user = [r for r in pf if not r["flow"].startswith(("deploy", "governance"))]
        u_bytes = [r["calldataBytes"] for r in user]
        u_floor = [15_000 + FLOOR_PER_BYTE_7976 * b for b in (min(u_bytes), max(u_bytes))]
        u_gas = [v for r in user for v in (r["mainnet"], r["sepolia"], r["hoodi"])]
        flows = f"{len(pf)} flows"
        formula = f"{tx['gasUsed']:,} = {base:,} + {FLOOR_PER_BYTE_7976} x {tx['calldataBytes']:,}"
        want("README.md", f"| Howl transactions where the EIP-7976 calldata floor sets gasUsed | {len(sched)} of {n_tx} replayed "
             f"on Sepolia and Hoodi: the governance \"{name}\" ({tx['calldataBytes']:,} B; {formula}). The {flows} of "
             f"RESULTS.md section 2 (the {len(user)} user flows, the governance batch execute and the 31-transaction deploy) "
             f"all run above their floor | MEASURED, DERIVED |", "replay.json")
        want("RESULTS.md", f"EIP-7976's floor sets gasUsed for {len(sched)} of the {n_tx} replayed transactions on Sepolia and "
             f"on Hoodi (0 of {n_tx} under Osaka's rules on mainnet): the governance \"{name}\", {tx['calldataBytes']:,} B, "
             f"gasUsed {formula} (`itemize-sepolia` index {idx}, the trace reports the same gasUsed", "replay.json, itemized.json")
        want("RESULTS.md", f"It sets gasUsed for none of the {flows} above (the 31-transaction deploy, the governance batch "
             f"execute and {len(user)} user flows): a Howl user flow carries about {min(u_bytes) / 1000:.1f} to "
             f"{max(u_bytes) / 1000:.1f} KB, so its floor (15,000 + {FLOOR_PER_BYTE_7976} per byte, about "
             f"{u_floor[0] / 1e6:.1f}M to {u_floor[1] / 1e6:.1f}M) stays below its execution ({min(u_gas) / 1e6:.1f}M to "
             f"{max(u_gas) / 1e6:.1f}M), and the governance batch execute ({gov['calldataBytes']:,} B) has a floor of "
             f"{gov['split']['floor']:,} against gasUsed {gov['gasUsed']:,}", "replay.json, per-flow.json")
        if not above:
            want("RESULTS.md", "a replayed transaction other than the schedule sits at or below its floor", "replay.json")
    created = {c for tx in load(ROOT, "glamsterdam", "bundles", "mainnet.json.gz")["transactions"] for c in tx["created"]}
    want("RESULTS.md", f"(mainnet {len(replays['mainnet']['emptiedAddresses'])}, Sepolia "
         f"{len(replays['sepolia']['emptiedAddresses'])}, Hoodi {len(replays['hoodi']['emptiedAddresses'])} of "
         f"{len(created)}, in the full {replays['mainnet']['transactions']}-transaction replays)", "replay.json")

    orp = replays["mainnet"]["rows"]
    resp = load(R, ITEMIZE_OSAKA, "responses.json.gz")
    by_calls: Counter = Counter()
    for r, body in zip(osk, resp):
        if r["name"] == REVEAL:
            continue
        fr: list[dict] = []
        modexp_frames(body["result"], fr)
        by_calls[(len(fr), orp[r["index"]]["gasUsed"] - orp[r["index"]]["anvilGasUsed"])] += 1
    n_calls = sum(by_calls.values())
    want("RESULTS.md", f"the MODEXP repricing in {n_calls} of {n_calls} traced calls", "itemize mainnet + replay")
    want("RESULTS.md", f"each of the {by_calls[(3, 8_097)]} single-proof transactions costs 3 x (4,048 - 1,349) = 8,097 more",
         "itemize mainnet + replay")
    want("RESULTS.md", f"make five MODEXP calls, costs 5 x 2,699 = 13,495 more" if by_calls[(5, 13_495)] == 1
         else "governance batch MODEXP count changed", "itemize mainnet + replay")
    want("RESULTS.md", f"the {by_calls[(0, 0)]} traced calls with no MODEXP call cost the same", "itemize mainnet + replay")

    hx = load(R, HASH_EXIT, "hash-exit-itemized.json")["rows"]
    for r in hx:
        want("RESULTS.md", f"| {HASH_EXIT_LABELS.get(r['case'], r['case'])} | {r['calldataBytes']:,} | "
             f"{r['forgeEstimate']:,} | {r['osaka']:,} | {r['glamsterdam']:,} | {r['delta']:+,} | {r['base_2780']:+,} | "
             f"{r['state_8037']:+,} ({r['stateBytes']}) | {r['regular']:+,} |", f"{HASH_EXIT}/hash-exit-itemized.json")
    d32 = next(r for r in hx if r["case"] == "key owner, exit of a new address, depth 32")
    want("README.md", f"| {d32['osaka']:,} to {d32['glamsterdam']:,} ({pct(d32['glamsterdam'], d32['osaka'])}; "
         f"{d32['stateBytes'] // STATE_BYTES_PER_SLOT} new slots, {d32['state_8037']:+,} state gas) |", "hash-exit")
    hx_by = {r["case"]: r for r in hx}
    late32, late20 = (hx_by[f"key owner, later note of the address, depth {d}"] for d in (32, 20))
    want("RESULTS.md", f"an address's exit writes {d32['stateBytes'] // STATE_BYTES_PER_SLOT} new storage slots "
         f"({d32['stateBytes']} state bytes, {d32['state_8037']:+,} state gas, {pct(d32['glamsterdam'], d32['osaka'])} at depth 32); "
         f"each later note of the same address writes {late32['stateBytes'] // STATE_BYTES_PER_SLOT} ({late32['state_8037']:+,}, "
         f"{pct(late32['glamsterdam'], late32['osaka'])} at depth 32 and {pct(late20['glamsterdam'], late20['osaka'])} at depth 20)",
         "hash-exit")
    want("README.md", "| Howl hash exit of an address on its test harness, depth 32, Osaka to Glamsterdam |", "RESULTS.md section 2b")
    cold = [r["osaka"] - r["forgeEstimate"] for r in hx]
    want("RESULTS.md", f"(a real transaction starts cold: {min(cold):+,} to {max(cold):+,})", "hash-exit")
    if d32["state_8037"] != d32["stateBytes"] * COST_PER_STATE_BYTE:
        want("RESULTS.md", "hash exit state gas is not a whole number of state bytes", "hash-exit")

    tb = load(ROOT, "rows", "table.json")["rows"]
    t_by = {r["id"]: r for r in tb}
    for r in tb:
        glam = cell(r["glamsterdam"]) + (" (DERIVED)" if r["glamsterdam"] is not None and r.get("glamsterdamTag") else "")
        want("RESULTS.md", f"| {SECTION3_LABELS[r['id']]} |", "rows/table.json")
        want("RESULTS.md", f"| {cell(r['calldataBytes'])} | {cell(r['osaka'])} | {glam} | {cell(r['glamsterdamHoodi'])} |",
             f"rows/table.json {r['id']}")
    g16 = load(ROOT, t_by["groth16-bls12-381-withdraw"]["source"], "row.json")["rows"]
    ex = {r["verifyExecution"] for r in g16 if r["statement"] == "withdraw"}
    if len(ex) == 1:
        want("README.md", f"verify() | {ex.pop():,} execution on all three networks |", "groth16 row.json")
    else:
        want("README.md", "Groth16 withdraw execution differs across networks", "groth16 row.json")
    wt, ww_ = t_by["howl-whir-staged-transfer"], t_by["howl-whir-staged-withdraw"]
    want("README.md", f"| {wt['osaka']:,} and {ww_['osaka']:,} under Osaka; {wt['glamsterdam']:,} and "
         f"{ww_['glamsterdam']:,} under Glamsterdam |", "rows/table.json")
    tacit = load(ROOT, "rows", "saved", "tacit-starfish", "row.json")["blocks"]
    proj = [b["glamsterdamProjected"] for b in tacit]
    extra = [b["glamsterdamProjected"] - b["gasUsed"] for b in tacit]
    ratio = [(b["glamsterdamProjected"] / b["gasUsed"] - 1) * 100 for b in tacit]
    want("RESULTS.md", f"+{min(extra) / 1e6:.2f}M to +{max(extra) / 1e6:.2f}M per block (+{min(ratio):.1f}% to +{max(ratio):.1f}%, "
         f"DERIVED, execution held", "tacit row.json")
    want("README.md", f"| {t_by['tacit-starfish-mainnet']['osaka']} ({len(tacit)} latest landings); "
         f"{min(proj) / 1e6:.2f}M to {max(proj) / 1e6:.2f}M under EIP-7976 |", "tacit row.json")
    want("README.md", f"| {t_by['tornado-withdraw-1eth']['osaka']} and {t_by['privacy-pools-withdraw']['osaka']} "
         f"({t_by['tornado-withdraw-1eth']['transactions']} each) |", "rows/table.json")
    zk = t_by["zksync-airbender-v3"]
    want("README.md", f"| {zk['osaka']:,} to {zk['glamsterdam']:,}: the floor binds |", "rows/table.json")
    for rid in ("tornado-withdraw-1eth", "privacy-pools-withdraw"):
        q = load(ROOT, "rows", "saved", rid, "logs.request.json")["params"][0]
        want("RESULTS.md", f"withdrawal event log over blocks {int(q['fromBlock'], 16):,} to {int(q['toBlock'], 16):,}",
             f"rows/saved/{rid}/logs.request.json")

    out.extend(hoodi_snippets())

    rows = 0
    for d in PROBE_DIRS:
        s, diffs = probe_check.rebuild(d)
        rows += len(s["rows"]) if not diffs else 0
    want("README.md", f"| Rule probes, {len(PROBE_DIRS)} runs on 3 networks | {rows} of {rows} match the EIP formulas |",
         "probes/saved")
    want("RESULTS.md", f"## 1. Rule probes (MEASURED, {rows} of {rows} match their derivation)", "probes/saved")

    with open(os.path.join(ROOT, "scripts", "plant-check.sh")) as f:
        plants = sum(1 for line in f if re.match(r"\s*plant(_cmd)? [a-z0-9-]+ ", line))
    want("README.md", f"# {plants} planted errors: each red, restored by sha256, green", "scripts/plant-check.sh")
    want("RESULTS.md", f"{plants} of {plants} turn their checks red", "scripts/plant-check.sh")
    want("RESULTS.md", f"`scripts/plant-check.sh` plants {plants} errors:", "scripts/plant-check.sh")
    want("REPRODUCE.md", f"# {plants} planted errors: each red, restored by sha256, green", "scripts/plant-check.sh")
    tests = unittest.defaultTestLoader.discover(os.path.join(ROOT, "txcost")).countTestCases()
    want("README.md", f"# {tests} known-answer tests", "txcost/test_txcost.py")
    want("RESULTS.md", f"Known-answer tests: {tests} of {tests}", "txcost/test_txcost.py")
    want("REPRODUCE.md", f"# {tests} known-answer tests, incl. two saved mainnet receipts", "txcost/test_txcost.py")
    return out


def hoodi_snippets() -> list[tuple[str, str, str]]:
    """The Hoodi rows under live Glamsterdam rules: one pinned block, and how they compare with Sepolia."""
    out: list[tuple[str, str, str]] = []

    def want(doc: str, text: str, src: str) -> None:
        out.append((doc, text, src))

    heads = [load(d, "head.block.response.json")["result"] for d in HOODI_PROBES]
    heads += [load(R, d, "head.json") for d in (HOODI_LIVE, HOODI_LIVE_2)]
    heads += [load(ROOT, HOODI_ROWS[k][0], "hoodi", "head.response.json.gz")["result"] for k in ("ultrahonk", "groth16")]
    blocks = {int(h["number"], 16) for h in heads}
    bal = all(h.get("blockAccessListHash") for h in heads)
    # The WHIR runner saves no head: its simulated blocks must sit on the pinned head (parentHash) and carry a block
    # access list hash themselves.
    hashes = {h["hash"] for h in heads}
    for c in ("transfer", "withdraw"):
        for k in ("honest", "tampered"):
            sim = load(ROOT, HOODI_ROWS["whir"][0], "hoodi", f"{c}-{k}.response.json.gz")["result"]
            bal = bal and bool(sim) and sim[0]["parentHash"] in hashes and all(b.get("blockAccessListHash") for b in sim)
    if len(hashes) != 1:
        bal = False
    pinned = [load(ROOT, HOODI_ROWS["whir"][0], "hoodi", f"{c}-{k}.request.json.gz")["params"][1]
              for c in ("transfer", "withdraw") for k in ("honest", "tampered")]
    pinned += [x["batch"][1]["params"][1] for x in load(R, HOODI_ITEMIZE, "requests.json.gz")]
    sources = [load(R, d, "source.json")["block"] for d in (HOODI_LIVE, HOODI_LIVE_2, HOODI_ITEMIZE)]
    sources += [load(ROOT, v[0], "source.json")["block"] for v in HOODI_ROWS.values()]
    if blocks != {HOODI_BLOCK} or not bal or set(pinned) != {hex(HOODI_BLOCK)} or set(sources) != {HOODI_BLOCK}:
        want("RESULTS.md", f"the Hoodi runs are not all pinned to block {HOODI_BLOCK:,} with a block access list hash",
             "Hoodi heads and requests")
    want("README.md", f"pinned to Hoodi block {HOODI_BLOCK:,}", "Hoodi heads")
    want("RESULTS.md", f"pinned to Hoodi block {HOODI_BLOCK:,}", "Hoodi heads")
    limit = {int(h["gasLimit"], 16) for h in heads}
    want("RESULTS.md", f"block gas limit {limit.pop():,}" if len(limit) == 1 else "Hoodi gas limit differs", "Hoodi heads")

    n_ok = n_all = 0
    for d in HOODI_PROBES:
        s, diffs = probe_check.rebuild(d)
        exp = probe_check.expected(s["ruleByTimestamp"])
        for r in s["rows"]:
            n_all += 1
            w = exp[r["probe"]]
            n_ok += (not diffs and s["ruleByTimestamp"] == "glamsterdam" and
                     (r["status"] == 0 if w is None else (r["status"], r["gasUsed"]) == (1, w)))
    sep = {r["probe"]: (r["status"], r["gasUsed"]) for r in load(ROOT, "probes", "saved", "20261213T0931Z-sepolia",
                                                              "summary.json")["rows"] if r["probe"] != "create-65537"}
    eq = sum(1 for d in HOODI_PROBES for r in load(d, "summary.json")["rows"]
             if r["probe"] in sep and (r["status"], r["gasUsed"]) == sep[r["probe"]])
    want("RESULTS.md", f"{len(HOODI_PROBES)} endpoints: {n_ok} of {n_all} probes match the Glamsterdam derivation",
         "probes/saved/20261216T0304Z-hoodi-glam-*")
    want("RESULTS.md", f"equal to Sepolia's in {eq} of {len(sep) * len(HOODI_PROBES)}", "probes/saved")
    want("README.md", f"and {eq} of {len(sep) * len(HOODI_PROBES)} probes", "probes/saved")

    live, again = load(R, HOODI_LIVE, "replay.json"), load(R, HOODI_LIVE_2, "replay.json")
    sched, sepo = load(R, FULL["hoodi"], "replay.json"), load(R, FULL["sepolia"], "replay.json")
    same = lambda a, b: sum(1 for x, y in zip(a["rows"], b["rows"]) if (x["status"], x["gasUsed"]) == (y["status"], y["gasUsed"]))
    n = len(live["rows"])
    want("RESULTS.md", f"{live['statusOk']} of {n} transactions status 1", f"{HOODI_LIVE}/replay.json")
    want("RESULTS.md", f"equal to the 2026-12-13 Hoodi replay in {same(live, sched)} of {n} transactions", "replay.json")
    want("RESULTS.md", f"the two endpoints agree in {same(live, again)} of {n}", "replay.json")
    ex = fl = 0
    for x, y in zip(sepo["rows"], live["rows"]):
        if x["split"]["floor_binds"] or y["split"]["floor_binds"]:
            fl += x["gasUsed"] == y["gasUsed"]
        else:
            ex += x["split"]["execution"] == y["split"]["execution"]
    eq_gas = sum(1 for x, y in zip(sepo["rows"], live["rows"]) if x["gasUsed"] == y["gasUsed"])
    mix = [y["gasUsed"] - x["gasUsed"] for x, y in zip(sepo["rows"], live["rows"]) if x["gasUsed"] != y["gasUsed"]]
    by12 = all(d == 12 * (x["zeroBytes"] - y["zeroBytes"]) for d, x, y in
               ((y["gasUsed"] - x["gasUsed"], x, y) for x, y in zip(sepo["rows"], live["rows"])) if d)
    want("RESULTS.md", f"gasUsed equal in {eq_gas} of {n}; execution equal in {ex} of {n - fl} and the floor-bound "
         f"transaction equal ({fl} of {fl}); the other {len(mix)} differ by {min(mix):+,} to {max(mix):+,} gas"
         + (", 12 gas per zero byte of difference" if by12 else ", NOT 12 gas per zero byte"), "replay.json")
    want("README.md", f"equal in {eq_gas} of {n} transactions; the other {len(mix)} differ by {min(mix):+,} to "
         f"{max(mix):+,} gas", "replay.json")
    want("RESULTS.md", byte_mix_classes(sepo, live), "glamsterdam/bundles, replay.json")
    pf_live = load(R, HOODI_TABLE, "per-flow.json")["rows"]
    d_flow = [r["hoodi"] - r["sepolia"] for r in pf_live]
    k = sum(1 for r, d in zip(pf_live, d_flow)
            if d == r["delta_hoodi"]["calldata_mix_gas"] - r["delta_sepolia"]["calldata_mix_gas"])
    want("RESULTS.md", f"Hoodi minus Sepolia equals the byte-mix difference in {k} of {len(pf_live)} flows "
         f"({min(d_flow):+,} to {max(d_flow):+,} gas)", f"{HOODI_TABLE}/per-flow.json")
    want("RESULTS.md", f"(Sepolia {len(sepo['emptiedAddresses'])}, Hoodi {len(live['emptiedAddresses'])}), which leaves the "
         f"same empty accounts; the canonical Safe stack matches on both "
         f"({len(sepo['safeStackOverridden']) + len(live['safeStackOverridden'])} overridden)", "replay.json")
    hh, sh = load(R, HOODI_LIVE, "head.json"), load(R, FULL["sepolia"], "head.json")
    old_h = load(R, FULL["hoodi"], "replay.json")
    want("RESULTS.md", f"Hoodi's base fee ({int(hh['baseFeePerGas'], 16):,} wei) and Sepolia's ({int(sh['baseFeePerGas'], 16):,} "
         f"wei) set no gas, and the per-call gas limit ({live['gasPerCall'] // 10**6}M at Hoodi's new "
         f"{round(int(hh['gasLimit'], 16) / 1e6)}M block limit, {old_h['gasPerCall']:,} under the "
         f"{round(int(load(R, FULL['hoodi'], 'head.json')['gasLimit'], 16) / 1e6)}M limit of 2026-12-13)", "head.json, replay.json")
    want("RESULTS.md", f"base fee {int(hh['baseFeePerGas'], 16):,} wei", "head.json")

    hi, si = load(R, HOODI_ITEMIZED, "itemized.json")["rows"], load(R, ITEMIZED, "itemized.json")["rows"]
    keys = ("osaka", "base_2780", "state_8037", "stateBytes", "regular", "verifierGlamsterdam", "verifierOsaka")
    flows_eq = sum(1 for a, b in zip(hi, si) if a["flow"] == b["flow"] and all(a.get(k) == b.get(k) for k in keys))
    want("RESULTS.md", f"identical to Sepolia's in {flows_eq} of {len(si)} flows", f"{HOODI_ITEMIZED}/itemized.json")
    hr = load(R, HOODI_ITEMIZE, "itemized.json")["rows"]
    rp = {i: r for i, r in enumerate(live["rows"])}
    hits = sum(1 for r in hr if r["gasUsed"] == rp[r["index"]]["gasUsed"])
    want("RESULTS.md", f"Hoodi {hits} of {len(hr)}", "itemize hoodi")

    eq_rows = tot = 0
    for k, (new, old) in HOODI_ROWS.items():
        key = "circuit" if k == "whir" else "statement"
        o = {r[key]: r for r in load(ROOT, old, "row.json")["rows"] if r["network"] == "sepolia"}
        for r in load(ROOT, new, "row.json")["rows"]:
            tot += 1
            eq_rows += all(r[f] == o[r[key]].get(f) for f in r if f not in ("network", "block"))
    want("RESULTS.md", f"equal Sepolia's in every field, {eq_rows} of {tot}", "rows/results/*-hoodi")
    want("README.md", f"verifier runs equal Sepolia's in {eq_rows} of {tot}", "rows/results/*-hoodi")
    return out


SAFE_EXEC = bytes.fromhex("6a761202")
SAFE_SIGNATURES_ARG = 9


def byte_mix_classes(sepo: dict, live: dict) -> str:
    """Where the Sepolia and Hoodi bundles differ, for the transactions whose gasUsed differs, in RESULTS.md's wording."""
    txs = {n: load(ROOT, "glamsterdam", "bundles", f"{n}.json.gz")["transactions"] for n in ("sepolia", "hoodi")}
    word = lambda b, i: int.from_bytes(b[i:i + 32], "big")
    same_len = identical = same_zeros = 0
    proof, sigs, safe_other, create = [], [], [], []
    for i, (s, h, x, y) in enumerate(zip(txs["sepolia"], txs["hoodi"], sepo["rows"], live["rows"])):
        a, b = bytes.fromhex(s["input"][2:]), bytes.fromhex(h["input"][2:])
        same_len += len(a) == len(b)
        identical += a == b
        same_zeros += a != b and a.count(0) == b.count(0)
        if x["gasUsed"] == y["gasUsed"] or len(a) != len(b) or (s["to"] or "") != (h["to"] or ""):
            continue
        diff = [k for k in range(len(a)) if a[k] != b[k]]
        if s["to"] is None:
            create.append((i, diff[0], diff[-1], len(a)))
        elif a[:4] == SAFE_EXEC:
            off = 4 + word(a, 4 + 32 * SAFE_SIGNATURES_ARG)
            start, end = off + 32, off + 32 + word(a, off)
            (sigs if all(start <= k < end for k in diff) else safe_other).append(i)
        else:
            proof.append(i)
    n = len(sepo["rows"])
    idx = lambda xs: ", ".join(str(i) for i in xs)
    cr = "; ".join(f"bytes {lo:,} to {hi:,} of {ln:,} (transaction {i})" for i, lo, hi, ln in create)
    return (f"The two bundles carry the same transactions at the same calldata length ({same_len} of {n}): {identical} "
            f"identical, {n - identical} with different bytes "
            f"({same_zeros} of them with the same number of zero bytes). Of the "
            f"{len(proof) + len(sigs) + len(safe_other) + len(create)} whose gasUsed differs, {len(proof)} are calls to "
            f"Howl's pool, keystore and Kage contracts that carry proofs bound to `block.chainid`; {len(sigs)} are Safe "
            f"`execTransaction` calls whose arguments match up to the owner signatures, and only the signatures differ "
            f"(transactions {idx(sigs)}; a Safe owner signs an EIP-712 domain that holds the chain id, INFERRED); "
            f"{len(safe_other)} is a Safe `execTransaction` whose Timelock batch and signatures differ (transaction "
            f"{idx(safe_other)}, the governance deploy-queue execute); {len(create)} is a deploy create whose creation "
            f"data differs in {cr}.")


def main() -> int:
    docs: dict[str, str] = {}
    fails = []
    checks = snippets()
    for doc, text, src in checks:
        if doc not in docs:
            with open(os.path.join(ROOT, doc)) as f:
                docs[doc] = " ".join(f.read().split())
        if " ".join(text.split()) not in docs[doc]:
            fails.append(f"{doc}: missing {text!r} (from {src})")
    print(f"check_docs: {len(checks) - len(fails)} of {len(checks)} rendered snippets found in README.md, RESULTS.md and REPRODUCE.md")
    for x in fails:
        print("  FAIL " + x)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
