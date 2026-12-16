#!/usr/bin/env python3
"""Per-flow Howl gas from replay outputs: one column per network, and the Glamsterdam change split by EIP.

Usage: table.py --base <replay dir> --glam <replay dir> [--glam <replay dir> ...] --out <dir>
  --base  a replay on pre-Glamsterdam rules (mainnet, Osaka)
  --glam  replays on Glamsterdam rules (Sepolia, Hoodi)
Writes <out>/per-flow.json and <out>/per-flow.md.

For each flow, Delta = gasUsed(Glamsterdam) - gasUsed(base), split into:
  base     intrinsic change from EIP-2780 on the same bytes (21,000 -> 15,000 for a call; 53,000 -> 24,000 for a create)
  calldata_mix_gas  standard calldata gas difference between the two bundles: same length, different zero and
           non-zero byte mix (chain-bound proofs, Safe owner signatures and deploy data differ)
  floor    the EIP-7976 floor surcharge when the floor binds under Glamsterdam (0 otherwise)
  exec     the remainder: execution repricing (EIP-8037 state gas, EIP-8038 state access, and any other change)
Every number is MEASURED (eth_simulateV1 gasUsed) except the split, which is DERIVED with txcost's formulas.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402


FLOWS = [
    ("deploy: 31 deploy.ts transactions (sum)", lambda r: r["step"] == "deploy", True),
    ("governance batch execute (Gov Safe -> Timelock)", lambda r: r["label"] == "flows: deploy queue execute (Gov Safe -> Timelock)", False),
    ("deposit", lambda r: r["label"] == "flows: deposit", False),
    ("private transfer", lambda r: r["label"] == "flows: privateTransfer", False),
    ("withdraw", lambda r: r["label"] == "flows: withdraw", False),
    ("split", lambda r: r["label"] == "flows: split", False),
    ("join", lambda r: r["label"] == "flows: join", False),
    ("keystore register", lambda r: r["label"] == "flows: keystore register", False),
    ("deposit to a keystore account", lambda r: r["label"] == "flows: deposit to a keystore account", False),
    ("keystore spend (withdraw by a keystore account)", lambda r: r["label"] == "flows: withdraw by a keystore account", False),
    ("keystore rotate schedule", lambda r: r["label"] == "flows: keystore rotate schedule", False),
    ("posting escrow complete", lambda r: r["label"] == "flows: completePosting", False),
    ("Kage taker deposit", lambda r: r["label"] == "flows: Kage taker deposit", False),
    ("Kage maker deposit", lambda r: r["label"] == "flows: Kage maker deposit", False),
    ("Kage settleSwap", lambda r: r["label"] == "flows: Kage settleSwap", False),
]
# The wallet client's user path on a warm pool (after every flow above); present in full replays only.
CLIENT_FLOWS = [
    (f"warm pool, client: {name}", (lambda n: lambda r: r["label"] == f"client-path-1: {n}")(name), False)
    for name in ("deposit", "transfer", "split", "join", "withdraw", "register account", "deposit to the account",
                 "withdraw from the account")
]


def shape(r: dict) -> t.TxShape:
    return t.TxShape(r["zeroBytes"], r["calldataBytes"] - r["zeroBytes"], r["create"], False, False, 0, 0, 0)


def load(d: str) -> dict:
    with open(os.path.join(d, "replay.json")) as f:
        return json.load(f)


def pick(rows: list[dict], pred, total: bool) -> list[dict]:
    got = [r for r in rows if pred(r)]
    if not got:
        raise SystemExit("a flow matched no transaction")
    return got if total else got[:1]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--glam", action="append", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    base = load(a.base)
    glams = [load(g) for g in a.glam]
    for g in glams:
        if len(g["rows"]) != len(base["rows"]):
            raise SystemExit("replays cover different transaction sets")
    out_rows = []
    flows = FLOWS + (CLIENT_FLOWS if any((r["label"] or "").startswith("client-path-1") for r in base["rows"]) else [])
    for name, pred, total in flows:
        b = pick(base["rows"], pred, total)
        row = {"flow": name, "transactions": len(b), "calldataBytes": sum(r["calldataBytes"] for r in b),
               "anvilGasUsed": sum(r["anvilGasUsed"] for r in b), base["network"]: sum(r["gasUsed"] for r in b)}
        for g in glams:
            gr = pick(g["rows"], pred, total)
            used = sum(r["gasUsed"] for r in gr)
            sg = [shape(x) for x in gr]
            so = [shape(y) for y in b]
            # EIP-2780 on the same bytes, then the calldata difference between the two bundles (each network's bundle
            # carries its own chain-bound proof, Safe signature and deploy bytes at the same lengths).
            d_base = sum(t.intrinsic_gas("glamsterdam", x) - t.intrinsic_gas(base["rule"], x) for x in sg)
            d_bytes = sum(t.intrinsic_gas(base["rule"], x) - t.intrinsic_gas(base["rule"], y) for x, y in zip(sg, so))
            # When the floor binds under Glamsterdam its execution is unknown; the surcharge is then taken against the
            # base network's execution (INFERRED, flagged by floorBinds_<network>).
            d_floor = sum(x["split"]["floor"] - x["split"]["intrinsic"] - (y["split"]["execution"] or 0)
                          if x["split"]["floor_binds"] else 0 for x, y in zip(gr, b))
            delta = used - row[base["network"]]
            row[g["network"]] = used
            row[f"delta_{g['network']}"] = {"total": delta, "base_2780": d_base, "calldata_mix_gas": d_bytes,
                                            "floor_7976": d_floor, "execution": delta - d_base - d_bytes - d_floor}
            row[f"floorBinds_{g['network']}"] = any(x["split"]["floor_binds"] for x in gr)
        out_rows.append(row)
    os.makedirs(a.out, exist_ok=True)
    meta = {"base": {k: base[k] for k in ("network", "rule", "baseBlock", "baseTime", "transactions", "statusOk")},
            "glam": [{k: g[k] for k in ("network", "rule", "baseBlock", "baseTime", "transactions", "statusOk")}
                     for g in glams],
            "rows": out_rows}
    with open(os.path.join(a.out, "per-flow.json"), "w") as f:
        json.dump(meta, f, indent=1)
    nets = [base["network"]] + [g["network"] for g in glams]
    lines = ["| Flow | Calldata B | " + " | ".join(f"{n} gasUsed" for n in nets) + " | " +
             " | ".join(f"Delta {g['network']} (2780 base / calldata byte mix / 7976 floor / execution, gas)" for g in glams) + " |",
             "|---|---:|" + "---:|" * len(nets) + "---|" * len(glams)]
    for r in out_rows:
        cells = [r["flow"], f"{r['calldataBytes']:,}"] + [f"{r[n]:,}" for n in nets]
        for g in glams:
            d = r[f"delta_{g['network']}"]
            cells.append(f"{d['total']:+,} ({d['base_2780']:+,} / {d['calldata_mix_gas']:+,} / {d['floor_7976']:+,} / "
                         f"{d['execution']:+,})")
        lines.append("| " + " | ".join(cells) + " |")
    with open(os.path.join(a.out, "per-flow.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
