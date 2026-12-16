#!/usr/bin/env python3
"""Row runner: a staged Spartan + WHIR verify flow replayed by read-only eth_simulateV1 on each network.

The fixture is a saved eth_simulateV1 request of the flow: two creates (the openings contract and the staged verifier),
then the proof transaction and the stage transactions, then verify(). The matrix data contracts ride as code state
overrides. This runner keeps every call's data byte for byte, caps each call's gas at EIP-7825's 2^24 under pre-Glamsterdam rules (the
fixture's own limit otherwise), pins the sender's nonce to 0 and its balance by state
override, sets fees from the endpoint's head and replays the flow on top of `latest`. It replays the flow a second time
with one byte of the proof flipped, which must not end in verify() returning true. Offline, the final verify()
call must cost exactly its calldata floor under the block's rules (it reads a stored record; the floor binds). Nothing is signed or sent.

Usage: whir_staged.py --fixtures <dir> --rpc <url> [--rpc <url> ...] --out <dir> [--block <number>]
       whir_staged.py --check --out <dir>     (offline: re-derive row.json from the saved data and compare)
Reads <dir>/<circuit>.simulate-request.json.gz; writes <out>/<network>/<circuit>-{honest,tampered}.{request,response}
.json.gz and <out>/row.json.
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
import txcost as t  # noqa: E402

BALANCE = hex(10 ** 24)
TX_GAS_CAP = 16_777_216  # EIP-7825 per-transaction gas cap


def load_flow(path: str) -> list[dict]:
    with gzip.open(path, "rt") as f:
        return json.load(f)["params"][0]["blockStateCalls"]


def proof_call_index(blocks: list[dict]) -> int:
    """The proof transaction: the largest call to a contract (creates are excluded)."""
    sizes = [(len(b["calls"][0]["data"]), i) for i, b in enumerate(blocks) if b["calls"][0].get("to")]
    return max(sizes)[1]


def request_for(blocks: list[dict], base_fee: int, tamper: bool, capped: bool, at: str = "latest") -> dict:
    sender = blocks[0]["calls"][0]["from"]
    out = []
    proof_i = proof_call_index(blocks)
    for i, b in enumerate(blocks):
        call = dict(b["calls"][0])
        if tamper and i == proof_i:
            d = call["data"]
            mid = len(d) // 2 & ~1
            call["data"] = d[:mid] + format(int(d[mid:mid + 2], 16) ^ 0x01, "02x") + d[mid + 2:]
        if capped:
            call["gas"] = hex(min(int(call["gas"], 16), TX_GAS_CAP))
        call["maxFeePerGas"] = hex(2 * base_fee + 10 ** 9)
        call["maxPriorityFeePerGas"] = hex(10 ** 9)
        nb: dict = {"calls": [call]}
        if i == 0:
            so = dict(b.get("stateOverrides", {}))
            so[sender] = {"nonce": "0x0", "balance": BALANCE}
            nb["stateOverrides"] = so
        out.append(nb)
    return {"jsonrpc": "2.0", "id": 1, "method": "eth_simulateV1",
            "params": [{"blockStateCalls": out, "validation": True}, at]}


def save(path: str, body: dict) -> None:
    with gzip.open(path, "wt") as f:
        json.dump(body, f)


def fetch(fixtures: str, urls: list[str], out: str, block: int | None = None) -> None:
    flows = sorted(glob.glob(os.path.join(fixtures, "*.simulate-request.json.gz")))
    if not flows:
        raise SystemExit(f"no *.simulate-request.json.gz fixtures in {fixtures}")
    for url in urls:
        chain = int(t.post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []})["result"], 16)
        net = t.FORKS[chain]["name"]
        os.makedirs(os.path.join(out, net), exist_ok=True)
        for path in flows:
            circuit = os.path.basename(path).split(".")[0]
            blocks = load_flow(path)
            for kind in ("honest", "tampered"):
                head = t.post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber",
                                         "params": [hex(block) if block is not None else "latest", False]})["result"]
                capped = t.rule_at(chain, int(head["timestamp"], 16)) != "glamsterdam"
                req = request_for(blocks, int(head["baseFeePerGas"], 16), kind == "tampered", capped,
                                  head["number"] if block is not None else "latest")
                body = t.post_json(url, req, timeout=300)
                save(os.path.join(out, net, f"{circuit}-{kind}.request.json.gz"), req)
                save(os.path.join(out, net, f"{circuit}-{kind}.response.json.gz"), body)
                if "error" in body:
                    raise RuntimeError(f"{net} {circuit} {kind}: {json.dumps(body['error'])[:400]}")


def load(path: str) -> dict:
    with gzip.open(path, "rt") as f:
        return json.load(f)


def returns_true(call: dict) -> bool:
    return call["status"] == "0x1" and int(call.get("returnData") or "0x0", 16) == 1


def analyse(out: str) -> tuple[list[dict], list[str]]:
    """Rows from the saved requests and responses, and every identity that failed."""
    rows, failed = [], []
    for chain, fork in t.FORKS.items():
        d = os.path.join(out, fork["name"])
        for path in sorted(glob.glob(os.path.join(d, "*-honest.request.json.gz"))):
            circuit = os.path.basename(path)[: -len("-honest.request.json.gz")]
            req = load(path)
            honest = load(path.replace(".request.", ".response."))["result"]
            tampered = load(path.replace("-honest.request.", "-tampered.response."))["result"]
            rule = t.rule_at(chain, int(honest[0]["timestamp"], 16))
            per_tx = []
            for b, sim in zip(req["params"][0]["blockStateCalls"], honest, strict=True):
                c, r = b["calls"][0], sim["calls"][0]
                used = int(r["gasUsed"], 16)
                s = t.shape_of({"input": c["data"], "to": c.get("to"), "from": c["from"], "value": "0x0"})
                sp = t.split(rule, s, used)
                floor = t.floor_gas(rule, s)
                per_tx.append({"to": c.get("to"), "calldataBytes": s.calldata_bytes, "gasUsed": used,
                               "status": r["status"], "intrinsic": sp.intrinsic, "floor": floor,
                               "execution": sp.execution, "floorBinds": sp.floor_binds})
            creates = [x for x in per_tx if x["to"] is None]
            verify = [x for x in per_tx if x["to"] is not None]
            row = {
                "network": fork["name"], "rule": rule, "block": int(honest[0]["number"], 16), "circuit": circuit,
                "allStatusOk": all(x["status"] == "0x1" for x in per_tx),
                "honestReturnsTrue": returns_true(honest[-1]["calls"][0]),
                "tamperedRejected": not returns_true(tampered[-1]["calls"][0]),
                "verifyTransactions": len(verify), "verifyGas": sum(x["gasUsed"] for x in verify),
                "proofCalldataBytes": max(x["calldataBytes"] for x in verify),
                "createGas": sum(x["gasUsed"] for x in creates), "perTx": per_tx,
            }
            if not per_tx[-1]["floorBinds"]:
                failed.append(f"{fork['name']} {circuit}: verify() used {per_tx[-1]['gasUsed']}, expected exactly "
                              f"its calldata floor {per_tx[-1]['floor']} under {rule}")
            if not (row["allStatusOk"] and row["honestReturnsTrue"] and row["tamperedRejected"]):
                failed.append(f"{fork['name']} {circuit}: status or verdict check failed")
            rows.append(row)
    if not rows:
        failed.append(f"no saved flows under {out}")
    return rows, failed


def report(rows: list[dict]) -> None:
    for r in rows:
        print(f"{r['network']:8} {r['rule']:12} {r['circuit']:9} verify {r['verifyTransactions']} tx "
              f"{r['verifyGas']:>11,} gas (proof calldata {r['proofCalldataBytes']:,} B) creates "
              f"{r['createGas']:>11,} statuses ok {r['allStatusOk']} honest {r['honestReturnsTrue']} "
              f"tampered rejected {r['tamperedRejected']}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixtures")
    ap.add_argument("--rpc", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true", help="offline: re-derive row.json from saved data and compare")
    ap.add_argument("--block", type=int, help="replay on top of this block (default: the latest)")
    a = ap.parse_args(argv)
    if not a.check:
        if not a.fixtures or not a.rpc:
            ap.error("--fixtures and --rpc are required unless --check")
        fetch(a.fixtures, a.rpc, a.out, a.block)
    rows, failed = analyse(a.out)
    report(rows)
    doc = {"tag": "MEASURED", "rows": rows}
    if a.check:
        with open(os.path.join(a.out, "row.json")) as f:
            if json.load(f) != doc:
                failed.append("row.json differs from the rows re-derived from saved data")
    else:
        with open(os.path.join(a.out, "row.json"), "w") as f:
            json.dump(doc, f, indent=1)
    for m in failed:
        print("FAIL", m)
    print(f"whir_staged: {len(rows)} rows, {len(failed)} failures")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
