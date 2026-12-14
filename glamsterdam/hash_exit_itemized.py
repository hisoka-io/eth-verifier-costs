#!/usr/bin/env python3
"""Hash exit gas under Osaka and Glamsterdam from traced cases, itemized by EIP, with its checks.

Inputs: the forge cases (hash_exit_table.py output), itemize.py runs of the same cases on mainnet (Osaka) and Sepolia
(Glamsterdam), and optionally a second Sepolia run served by another client. Each case is one hashExit transaction
traced alone from forge's state right before the call (patch-hash-exit-dump.sh, hash_exit_state.py).
Columns: forge transaction estimate (execution inside the test, some slots warm), Osaka trace, Glamsterdam trace,
change = EIP-2780 base (DERIVED) + EIP-8037 state gas (MEASURED) + regular execution (DERIVED remainder).
Checks (exit 1 on any failure): every row of every run equals its raw saved trace, and no trace carries an error or
used the whole per-call gas limit (an out-of-gas trace fails here, whatever its total); regular counter = max(gasUsed + refund - state, floor); state gas a whole number of
state bytes; the second Sepolia client gives the same gasUsed and state gas; the Osaka trace is at least the forge
estimate (a real transaction starts cold) and at most COLD_START_MAX above it.

Usage: hash_exit_itemized.py --forge <hash-exit.json> --osaka <dir> --glam <dir> [--glam-second <dir>] --out <dir>
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
sys.path.insert(0, HERE)
import txcost as t  # noqa: E402
from hash_exit_state import CASES  # noqa: E402
from itemize_table import COST_PER_STATE_BYTE  # noqa: E402
from itemize import trace_fields  # noqa: E402

# Sanity bound on (Osaka trace - forge estimate): the cold-start surcharge of the call's accounts and slots, seen at
# +37,894 to +52,422; a trace that failed or took another path lands far outside it.
COLD_START_MAX = 100_000

TEST_OF = {label: f"test_gas_{suffix}" for suffix, label in CASES.items()}


def load(d: str) -> tuple[list[dict], list[dict], list[dict]]:
    """Rows, requests and responses of one itemize.py run; exits when a row is not its raw trace or the trace failed."""
    with open(os.path.join(d, "itemized.json")) as f:
        run = json.load(f)
    rows = run["rows"]
    with gzip.open(os.path.join(d, "requests.json.gz"), "rt") as f:
        reqs = json.load(f)
    with gzip.open(os.path.join(d, "responses.json.gz"), "rt") as f:
        resps = json.load(f)
    if not len(rows) == len(reqs) == len(resps):
        sys.exit(f"{d}: {len(rows)} rows, {len(reqs)} requests, {len(resps)} responses")
    bad = []
    for r, body in zip(rows, resps):
        got = trace_fields(body)
        if any(r.get(k) != v for k, v in got.items()):
            bad.append(f"{r['label']}: row differs from its raw trace")
        if got["error"] or got["gasUsed"] is None or got["gasUsed"] >= run["gasPerCall"]:
            bad.append(f"{r['label']}: trace failed (error {got['error']!r}, gasUsed {got['gasUsed']}, "
                       f"limit {run['gasPerCall']:,})")
    if bad:
        sys.exit(f"{d}: " + "; ".join(bad))
    return rows, reqs, resps


def call_of(req: dict) -> dict:
    return next(x for x in req["batch"] if x["id"] == 1)["params"][0]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--forge", "--osaka", "--glam", "--out"):
        ap.add_argument(k, required=True)
    ap.add_argument("--glam-second")
    a = ap.parse_args(argv)
    with open(a.forge) as f:
        forge = {c["test"]: c for c in json.load(f)["cases"]}
    o_rows, o_req, _ = load(a.osaka)
    g_rows, g_req, g_resp = load(a.glam)
    second = load(a.glam_second)[0] if a.glam_second else None
    fails, out = [], []
    for i, (o, g) in enumerate(zip(o_rows, g_rows)):
        if o["label"] != g["label"]:
            sys.exit(f"case order differs: {o['label']} vs {g['label']}")
        s_g = t.shape_of({**call_of(g_req[i]), "value": "0x0"})
        s_o = t.shape_of({**call_of(o_req[i]), "value": "0x0"})
        refund = int(g_resp[i]["result"].get("gasRefund", "0x0"), 16)
        floor = t.floor_gas("glamsterdam", s_g)
        if g["regularGasUsed"] != max(g["gasUsed"] + refund - g["stateGasUsed"], floor):
            fails.append(f"regular counter: {g['label']}")
        if g["stateGasUsed"] % COST_PER_STATE_BYTE:
            fails.append(f"state bytes: {g['label']}")
        if second is not None:
            sr = second[i]
            if (sr["gasUsed"], sr["stateGasUsed"]) != (g["gasUsed"], g["stateGasUsed"]):
                fails.append(f"second client differs: {g['label']}")
        fc = forge.get(TEST_OF[o["label"]])
        if fc is None:
            fails.append(f"no forge case for {o['label']}")
        if fc is not None and o["gasUsed"] < fc["transactionEstimate"]:
            fails.append(f"Osaka trace below the forge estimate: {o['label']}")
        if fc is not None and o["gasUsed"] - fc["transactionEstimate"] > COLD_START_MAX:
            fails.append(f"Osaka trace {o['gasUsed'] - fc['transactionEstimate']:+,} above the forge estimate: {o['label']}")
        d_base = t.intrinsic_gas("glamsterdam", s_g) - t.intrinsic_gas("prague", s_g)
        d_bytes = t.intrinsic_gas("prague", s_g) - t.intrinsic_gas("prague", s_o)
        delta = g["gasUsed"] - o["gasUsed"]
        out.append({"case": o["label"], "calldataBytes": s_g.calldata_bytes,
                    "forgeEstimate": fc["transactionEstimate"] if fc else None, "osaka": o["gasUsed"],
                    "glamsterdam": g["gasUsed"], "delta": delta, "base_2780": d_base, "calldata_mix_gas": d_bytes,
                    "state_8037": g["stateGasUsed"], "stateBytes": g["stateGasUsed"] // COST_PER_STATE_BYTE,
                    "regular": delta - d_base - d_bytes - g["stateGasUsed"],
                    "clients": [o["client"].split("/")[0], g["client"].split("/")[0]]
                    + ([second[i]["client"].split("/")[0]] if second else [])})
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "hash-exit-itemized.json"), "w") as f:
        json.dump({"rows": out, "checks": {"failures": fails}}, f, indent=1)
    lines = ["| Case | Calldata B | Forge estimate | Osaka | Glamsterdam | Change | EIP-2780 base | EIP-8037 state gas "
             "(state bytes) | Regular execution |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in out:
        fe = f"{r['forgeEstimate']:,}" if r["forgeEstimate"] else "-"
        lines.append(f"| {r['case']} | {r['calldataBytes']:,} | {fe} | {r['osaka']:,} | {r['glamsterdam']:,} | "
                     f"{r['delta']:+,} | {r['base_2780']:+,} | {r['state_8037']:+,} ({r['stateBytes']}) | "
                     f"{r['regular']:+,} |")
    with open(os.path.join(a.out, "hash-exit-itemized.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"hash_exit_itemized: {len(fails)} failures over {len(out)} cases" + ("" if not fails else ": " + "; ".join(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
