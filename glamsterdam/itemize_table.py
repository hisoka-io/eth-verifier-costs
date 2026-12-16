#!/usr/bin/env python3
"""Per-flow Howl gas, Osaka against Glamsterdam, with the change itemized by EIP from the clients' own counters.

Inputs: itemize.py runs on mainnet (Osaka) and Sepolia (Glamsterdam), and the two networks' full replays (for each
transaction's calldata shape, and for mainnet deploy totals: creations are traced on Sepolia only).
For each flow (the same flows as table.py), Delta = gasUsed(Sepolia) - gasUsed(mainnet) is split into:
  base_2780   intrinsic change from EIP-2780 on the same bytes                          DERIVED (txcost)
  calldata_mix_gas  standard calldata gas difference between the two bundles (proofs, Safe signatures, deploy data:
              same length, different zero and non-zero byte mix)                          DERIVED (txcost)
  state_8037  EIP-8037 state gas, the client's own stateGasUsed counter               MEASURED
  regular     the rest: change in regular execution gas (EIP-8038 state access, the regular part of EIP-8037's
              split of SSTORE and CREATE, and any other repricing)                     DERIVED (remainder)
and the proof verifier's own call frame is shown on both networks (MEASURED). State gas is also shown as state bytes
(stateGasUsed / 1,530, EIP-8037's cost per state byte): 64 per new storage slot, 120 per new account plus the code size.

Usage: itemize_table.py --osaka <itemize dir> --glam <itemize dir> --osaka-replay <dir> --glam-replay <dir> --out <dir>
Writes <out>/itemized.json and <out>/itemized.md.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
sys.path.insert(0, HERE)
import txcost as t  # noqa: E402
from table import CLIENT_FLOWS, FLOWS, shape  # noqa: E402

COST_PER_STATE_BYTE = 1_530  # EIP-8037


def load(d: str, name: str) -> dict:
    with open(os.path.join(d, name)) as f:
        return json.load(f)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--osaka", "--glam", "--osaka-replay", "--glam-replay", "--out"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    osk, glm = load(a.osaka, "itemized.json"), load(a.glam, "itemized.json")
    orp, grp = load(a.osaka_replay, "replay.json"), load(a.glam_replay, "replay.json")
    o_by = {r["index"]: r for r in osk["rows"]}
    g_by = {r["index"]: r for r in glm["rows"]}
    out = []
    for name, pred, total in FLOWS + CLIENT_FLOWS:
        idx = [i for i, r in enumerate(grp["rows"]) if pred(r)]
        if not total:
            idx = idx[:1]
        if not idx or any(i not in g_by for i in idx):
            raise SystemExit(f"{name}: not traced on the Glamsterdam network")
        osaka_traced = all(i in o_by for i in idx)
        o_used = sum((o_by[i]["gasUsed"] if osaka_traced else orp["rows"][i]["gasUsed"]) for i in idx)
        g_used = sum(g_by[i]["gasUsed"] for i in idx)
        state = sum(g_by[i]["stateGasUsed"] for i in idx)
        sg = [shape(grp["rows"][i]) for i in idx]
        so = [shape(orp["rows"][i]) for i in idx]
        d_base = sum(t.intrinsic_gas("glamsterdam", x) - t.intrinsic_gas(orp["rule"], x) for x in sg)
        d_bytes = sum(t.intrinsic_gas(orp["rule"], x) - t.intrinsic_gas(orp["rule"], y) for x, y in zip(sg, so))
        delta = g_used - o_used
        vo = [v["gasUsed"] for i in idx if osaka_traced for v in o_by[i]["verifierCalls"]]
        vg = [v["gasUsed"] for i in idx for v in g_by[i]["verifierCalls"]]
        out.append({
            "flow": name, "transactions": len(idx), "osaka": o_used, "osakaSource": "trace" if osaka_traced else "replay",
            "glamsterdam": g_used, "delta": delta, "base_2780": d_base, "calldata_mix_gas": d_bytes, "state_8037": state,
            "regular": delta - d_base - d_bytes - state, "stateBytes": state / COST_PER_STATE_BYTE,
            "verifierOsaka": vo, "verifierGlamsterdam": vg,
            "clients": sorted({g_by[i]["client"].split("/")[0] for i in idx}),
        })
    os.makedirs(a.out, exist_ok=True)
    meta = {"osaka": {"network": osk["network"], "rpc": osk["rpc"]}, "glamsterdam": {"network": glm["network"],
            "rpc": glm["rpc"]}, "rows": out}
    with open(os.path.join(a.out, "itemized.json"), "w") as f:
        json.dump(meta, f, indent=1)
    lines = ["| Flow | Osaka | Glamsterdam | Change | EIP-2780 base | calldata byte mix (gas) | EIP-8037 state gas (state bytes) "
             "| regular execution | verifier frame, Osaka / Glamsterdam | Glamsterdam clients |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in out:
        sb = r["stateBytes"]
        sb_s = f"{int(sb):,}" if sb == int(sb) else f"{sb:,.2f}"
        vo = ", ".join(f"{v:,}" for v in r["verifierOsaka"]) or ("-" if r["osakaSource"] == "trace" else "n/a")
        vg = ", ".join(f"{v:,}" for v in r["verifierGlamsterdam"]) or "-"
        lines.append(f"| {r['flow']} | {r['osaka']:,} | {r['glamsterdam']:,} | {r['delta']:+,} | {r['base_2780']:+,} | "
                     f"{r['calldata_mix_gas']:+,} | {r['state_8037']:+,} ({sb_s}) | {r['regular']:+,} | {vo} / {vg} | "
                     f"{', '.join(r['clients'])} |")
    with open(os.path.join(a.out, "itemized.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
