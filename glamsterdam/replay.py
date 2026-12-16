#!/usr/bin/env python3
"""Replays a rehearsal bundle on a public network with one read-only eth_simulateV1 call.

Every transaction of the bundle runs in order on top of the endpoint's latest block, each in a block carrying the
bundle's own timestamp (proofs bind root times) and its block-number gaps, from the same sender at the same nonce, with
the same calldata and value. Contracts are created inside the simulation. State overrides only: each sender gets a
balance and its rehearsal nonce and no code; an address the rehearsal created that already holds code, a nonce or a
balance on the target is emptied; the canonical Safe v1.4.1 stack is overridden only if the target's code differs.
Nothing is signed or sent.

Usage: replay.py --rpc <url> --bundle <bundle.json> --out <dir> [--upto <label text>] [--gas <per-call limit>]
                 [--block <number>]   (base block; default: the latest)
Writes <dir>/request.json.gz, <dir>/response.json.gz, <dir>/head.json and <dir>/replay.json (one row per transaction).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

BALANCE = hex(10**24)
MAX_FEE = hex(500 * 10**9)  # above any base fee the networks run; validation is on, fees are never paid
TX_MAX_GAS_LIMIT = 16_777_216  # EIP-7825


def empty(acct: dict) -> bool:
    return acct["code"] in ("0x", "") and int(acct["nonce"], 16) == 0 and int(acct["balance"], 16) == 0


def replay_rows(rule: str, txs: list[dict], body: dict) -> list[dict]:
    """One row per bundle transaction from the eth_simulateV1 response body; check.py rebuilds replay.json with it."""
    results = [c for blk in body["result"] for c in blk["calls"]]
    if len(results) != len(txs):
        raise ValueError(f"{len(results)} results for {len(txs)} transactions")
    rows = []
    for tx, c in zip(txs, results):
        used = int(c["gasUsed"], 16)
        s = t.shape_of({"input": tx["input"], "to": tx["to"], "from": tx["from"], "value": tx["value"]})
        row = {"block": tx["block"], "step": tx.get("step"), "label": tx.get("label"), "to": tx["to"],
               "selector": tx["input"][:10] if tx["to"] else None, "calldataBytes": s.calldata_bytes,
               "zeroBytes": s.zero_bytes, "create": s.is_create,
               "anvilGasUsed": tx["anvilGasUsed"], "gasUsed": used, "status": int(c["status"], 16),
               "error": (c.get("error") or {}).get("message")}
        try:
            row["split"] = t.split(rule, s, used).__dict__
        except t.InconsistentReceipt as e:
            row["split"] = {"error": str(e)}
        rows.append(row)
    return rows


def emptied_in(request: dict) -> list[str]:
    """Addresses the request empties: the overrides that set code 0x, nonce 0, balance 0 and empty storage."""
    ov = request["params"][0]["blockStateCalls"][0].get("stateOverrides", {})
    return sorted(a for a, o in ov.items() if o == {"code": "0x", "nonce": "0x0", "balance": "0x0", "state": {}})


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", required=True)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--upto", help="stop after the first transaction whose label contains this text")
    ap.add_argument("--gas", type=int, help="gas limit per call (default: 16,777,216 before Glamsterdam, else 150M)")
    ap.add_argument("--block", type=int, help="replay on top of this block (default: the latest)")
    a = ap.parse_args(argv)
    with open(a.bundle) as f:
        bundle = json.load(f)
    os.makedirs(a.out, exist_ok=True)
    rpc = t.Rpc(a.rpc, None, None)
    chain_id = int(rpc.call("eth_chainId", [], "chainId"), 16)
    if chain_id != bundle["chainId"]:
        sys.exit(f"bundle is for chain {bundle['chainId']}, endpoint is chain {chain_id}")
    head = rpc.call("eth_getBlockByNumber", [hex(a.block) if a.block is not None else "latest", False], "head")
    base_n, base_t = int(head["number"], 16), int(head["timestamp"], 16)
    first = bundle["blocks"][0]
    if first["timestamp"] <= base_t:
        sys.exit(f"bundle starts at {first['timestamp']}, not after the base block time {base_t}: regenerate it")
    # The endpoint applies the rules of each simulated block's timestamp, so the rule follows the bundle's clock.
    rule = t.rule_at(chain_id, first["timestamp"])
    if t.rule_at(chain_id, bundle["blocks"][-1]["timestamp"]) != rule:
        sys.exit("the bundle's clock crosses a fork activation: regenerate it with a clock lead on one side")
    gas = a.gas or (TX_MAX_GAS_LIMIT if rule != "glamsterdam" else min(150_000_000, int(head["gasLimit"], 16) - 1))

    txs = bundle["transactions"]
    if a.upto:
        cut = next((i for i, x in enumerate(txs) if a.upto in (x.get("label") or "")), None)
        if cut is None:
            sys.exit(f"no transaction label contains {a.upto!r}")
        txs = txs[: cut + 1]
        keep = {x["block"] for x in txs}
        bundle["blocks"] = [b for b in bundle["blocks"] if b["number"] in keep]
    overrides: dict[str, dict] = {}
    for tx in txs:
        if tx["from"] not in overrides:
            overrides[tx["from"]] = {"balance": BALANCE, "nonce": hex(tx["nonce"]), "code": "0x"}
    emptied = []
    for addr in sorted({c for tx in txs for c in tx["created"]}):
        acct = {
            "code": rpc.call("eth_getCode", [addr, head["number"]], "c"),
            "nonce": rpc.call("eth_getTransactionCount", [addr, head["number"]], "n"),
            "balance": rpc.call("eth_getBalance", [addr, head["number"]], "b"),
        }
        if not empty(acct):
            overrides[addr] = {"code": "0x", "nonce": "0x0", "balance": "0x0", "state": {}}
            emptied.append(addr)
    safe_overridden = []
    for addr, code in bundle["safeStackCode"].items():
        if rpc.call("eth_getCode", [addr, head["number"]], "s").lower() != code.lower():
            overrides[addr] = {"code": code}
            safe_overridden.append(addr)

    by_block: dict[int, list[dict]] = {}
    for tx in txs:
        by_block.setdefault(tx["block"], []).append(tx)
    # eth_simulateV1 needs strictly increasing block times, and anvil mines several blocks in one second (the
    # rehearsal's 7-day Timelock warp lands on the exact second). Consecutive anvil blocks that share a timestamp run
    # as one simulated block, in order, so every transaction keeps anvil's own timestamp; the block gas limit of a
    # merged block is raised to fit its calls.
    groups: list[list[dict]] = []
    for b in bundle["blocks"]:
        if groups and groups[-1][-1]["timestamp"] == b["timestamp"]:
            groups[-1].append(b)
        else:
            groups.append([b])
    calls_blocks = []
    for g in groups:
        calls = []
        for b in g:
            for tx in by_block[b["number"]]:
                c = {"from": tx["from"], "nonce": hex(tx["nonce"]), "gas": hex(gas), "value": tx["value"],
                     "input": tx["input"], "maxFeePerGas": MAX_FEE, "maxPriorityFeePerGas": "0x0"}
                if tx["to"]:
                    c["to"] = tx["to"]
                calls.append(c)
        # Contiguous numbers: a gap would make the endpoint insert empty blocks 12 s apart, overrunning the next stamp.
        ov = {"number": hex(base_n + len(calls_blocks) + 1), "time": hex(g[0]["timestamp"])}
        if len(calls) > 1:
            ov["gasLimit"] = hex(max(int(head["gasLimit"], 16), gas * len(calls)))
        blk = {"blockOverrides": ov, "calls": calls}
        if not calls_blocks:
            blk["stateOverrides"] = overrides
        calls_blocks.append(blk)
    merged = len(bundle["blocks"]) - len(groups)
    request = {"jsonrpc": "2.0", "id": 1, "method": "eth_simulateV1",
               "params": [{"blockStateCalls": calls_blocks, "validation": True}, head["number"]]}
    with gzip.open(os.path.join(a.out, "request.json.gz"), "wt") as f:
        json.dump(request, f)
    with open(os.path.join(a.out, "head.json"), "w") as f:
        json.dump(head, f, indent=1)
    body = t.post_json(a.rpc, request, timeout=900, tries=2)
    with gzip.open(os.path.join(a.out, "response.json.gz"), "wt") as f:
        json.dump(body, f)
    if "error" in body:
        sys.exit(f"eth_simulateV1: {json.dumps(body['error'])[:800]}")
    try:
        rows = replay_rows(rule, txs, body)
    except ValueError as e:
        sys.exit(str(e))
    summary = {"chainId": chain_id, "network": t.FORKS[chain_id]["name"], "rule": rule, "baseBlock": base_n,
               "baseTime": base_t, "bundleTimes": [first["timestamp"], bundle["blocks"][-1]["timestamp"]], "gasPerCall": gas, "transactions": len(rows), "upto": a.upto,
               "statusOk": sum(1 for r in rows if r["status"] == 1), "emptiedAddresses": emptied,
               "safeStackOverridden": safe_overridden, "blocksMerged": merged, "simulatedBlocks": len(groups), "rows": rows}
    with open(os.path.join(a.out, "replay.json"), "w") as f:
        json.dump(summary, f, indent=1)
    bad = [r for r in rows if r["status"] != 1]
    print(f"{summary['network']} ({rule}) base {base_n}: {summary['statusOk']} of {len(rows)} status 1; "
          f"{len(emptied)} created addresses emptied; Safe stack overridden: {len(safe_overridden)}; "
          f"{len(groups)} simulated blocks ({merged} same-second anvil blocks merged)")
    for r in bad[:10]:
        print(f"  block {r['block']} {r['step']} {r['label']}: {r['error']}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
