#!/usr/bin/env python3
"""Extracts Howl UltraHonk verify() fixtures from a traced rehearsal: each verifier's runtime code and the exact
verify(bytes,bytes32[]) calldata DarkPool sent it.

Inputs: a prestate.py output (the runtime code at the verifier address, in the state right before the flow) and the
itemize.py run of the same network (the verifier call frame of each flow, from debug_traceCall's callTracer).
Writes fixtures/howl-ultrahonk/<circuit>.runtime.hex, <circuit>.calldata.hex and manifest.json (sha256 of each file,
the flow it came from and the gas of the frame in that flow).

Usage: extract_howl_verify.py --prestate <prestate.json.gz> --itemize <itemize dir> --out <fixtures dir>
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import sys

CIRCUITS = {  # fixture name -> the flow whose verifier call it is taken from
    "deposit": "flows: deposit",
    "transfer": "flows: privateTransfer",
    "withdraw": "flows: withdraw",
    "split": "flows: split",
    "join": "flows: join",
    "keystore-register": "flows: keystore register",
    "posting": "flows: completePosting",
}
SELECTOR = "0xea50d0e4"


def frame(f: dict) -> dict | None:
    if (f.get("input") or "").startswith(SELECTOR):
        return f
    for c in f.get("calls", []) or []:
        x = frame(c)
        if x:
            return x
    return None


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prestate", required=True)
    ap.add_argument("--itemize", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with gzip.open(a.prestate, "rt") as f:
        pre = {x["index"]: x for x in json.load(f)["flows"]}
    with open(os.path.join(a.itemize, "itemized.json")) as f:
        rows = json.load(f)["rows"]
    with gzip.open(os.path.join(a.itemize, "responses.json.gz"), "rt") as f:
        responses = json.load(f)
    os.makedirs(a.out, exist_ok=True)
    manifest = {}
    for name, label in CIRCUITS.items():
        k = next(i for i, r in enumerate(rows) if r["label"] == label)
        fr = frame(responses[k]["result"])
        if fr is None or not (fr.get("output") or "").endswith("1"):
            sys.exit(f"{label}: no verifier frame returning true")
        code = pre[rows[k]["index"]]["prestate"][fr["to"].lower()]["code"]
        files = {"runtime": code, "calldata": fr["input"]}
        entry = {"flow": label, "verifier": fr["to"], "frameGasUsed": int(fr["gasUsed"], 16),
                 "runtimeBytes": (len(code) - 2) // 2, "calldataBytes": (len(fr["input"]) - 2) // 2}
        for kind, hexs in files.items():
            path = os.path.join(a.out, f"{name}.{kind}.hex")
            with open(path, "w") as f:
                f.write(hexs + "\n")
            entry[f"{kind}Sha256"] = hashlib.sha256((hexs + "\n").encode()).hexdigest()
        manifest[name] = entry
        print(f"{name}: verifier {fr['to']} runtime {entry['runtimeBytes']} B, calldata {entry['calldataBytes']} B, "
              f"frame gas {entry['frameGasUsed']:,}")
    with open(os.path.join(a.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
