#!/usr/bin/env python3
"""Row runner: Tacit STARFISH settlement per landed block, from mainnet receipts.

A landed block is one `land` transaction on the TacitBlocksV2 contract plus the transactions that verified its
statement on the terminal verifier contract (`begin`, then `step` calls). The runner reads both contracts' own event
logs over one block window (saved), takes the latest --count `Landed` events, and assigns to each the terminal
verifier transactions that came after the previous landing and before it. It requires exactly one
`StatementVerified(statement)` in that group, every `StateRecorded` in the group to carry the same statement, and,
when --trace-rpc is given, the statement to appear in the land transaction's call to the terminal verifier
(debug_traceTransaction, callTracer, saved). Each transaction then goes through txcost.

Addresses come from the deployed, source-verified contracts on Sourcify (TacitBlocksV2, CompiledTerminalVerifier);
the terminal verifier address is the one the land transaction calls.

Usage: tacit_blocks.py --rpc <url> [--trace-rpc <url>] --to <block> [--window 9000] [--count 5] --save <dir>
       tacit_blocks.py --replay <dir>        (offline, from the saved requests and responses)
Writes <dir>/row.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
import txcost as t  # noqa: E402

BLOCKS = "0x0000000000000c9e1d42cbd694a1dd3715e22d83"      # TacitBlocksV2
TERMINAL = "0x00000000000142412d89f92d9bb215f96cf8741d"    # CompiledTerminalVerifier
# keccak256 of the event signatures in the verified ABI (cast keccak "<signature>")
LANDED = "0x6b81a6ace4698ebd504b19c51c29db008487debb3ffbbd02be075388d6289742"           # Landed(uint256,bytes32,bytes32,address,bytes32)
STATE_RECORDED = "0x51110f31df4665be705f9a8fb0974246280261460ac211bc834e18cdfe8e5309"   # StateRecorded(bytes32,uint256,bytes32,bytes)
STATEMENT_VERIFIED = "0xba1889d425a72dc035cec0a8cee293a55033622e2644a2291eb14ce802f803fb"  # StatementVerified(bytes32)


def pos(log: dict) -> tuple[int, int]:
    return int(log["blockNumber"], 16), int(log["transactionIndex"], 16)


def calls_with(frame: dict, needle: str) -> bool:
    if (frame.get("to") or "").lower() == TERMINAL and needle in (frame.get("input") or "").lower():
        return True
    return any(calls_with(c, needle) for c in frame.get("calls", []))


def build(rpc: t.Rpc, trace: t.Rpc | None, meta: dict) -> tuple[dict, list[str]]:
    failed: list[str] = []
    window = {"fromBlock": hex(meta["to"] - meta["window"] + 1), "toBlock": hex(meta["to"])}
    landed = rpc.call("eth_getLogs", [{"address": BLOCKS, "topics": [LANDED], **window}], "landed-logs")
    terminal = rpc.call("eth_getLogs", [{"address": TERMINAL, **window}], "terminal-logs")
    landed = sorted(landed, key=pos)
    terminal = sorted(terminal, key=lambda x: (pos(x), int(x["logIndex"], 16)))
    blocks = []
    picked = landed[-meta["count"]:]
    for land in picked:
        i = landed.index(land)
        lo = pos(landed[i - 1]) if i > 0 else (meta["to"] - meta["window"], 0)
        group = [x for x in terminal if lo < pos(x) < pos(land)]
        verified = [x["topics"][1] for x in group if x["topics"][0] == STATEMENT_VERIFIED]
        h = land["transactionHash"]
        if i == 0:
            failed.append(f"{h}: no earlier landing inside the window; widen --window")
        if len(verified) != 1:
            failed.append(f"{h}: {len(verified)} StatementVerified events since the previous landing (expected 1)")
            continue
        stmt = verified[0]
        stray = [x for x in group if x["topics"][0] == STATE_RECORDED and x["topics"][1] != stmt]
        if stray:
            failed.append(f"{h}: {len(stray)} StateRecorded events for another statement")
        linked = None
        if trace is not None:
            frame = trace.call("debug_traceTransaction", [h, {"tracer": "callTracer"}], f"{h}.trace")
            linked = calls_with(frame, stmt[2:].lower())
            if not linked:
                failed.append(f"{h}: the land transaction does not pass statement {stmt} to the terminal verifier")
        txs = list(dict.fromkeys(x["transactionHash"] for x in group)) + [h]
        rows = [t.analyse(rpc, x, "glamsterdam") for x in txs]
        if any(r["status"] != 1 for r in rows):
            failed.append(f"{h}: a transaction of the block reverted")
        blocks.append({
            "land": h, "landBlock": int(land["blockNumber"], 16), "statement": stmt, "linkedByTrace": linked,
            "transactions": len(rows),
            "gasUsed": sum(r["observed"]["gas_used"] for r in rows),
            "settleGas": sum(r["observed"]["gas_used"] for r in rows[:-1]),
            "landGas": rows[-1]["observed"]["gas_used"],
            "calldataBytes": sum(r["calldataBytes"] for r in rows),
            "glamsterdamProjected": sum(r["projected"]["gas_used_min"] for r in rows),
            "floorBinds": sum(1 for r in rows if r["observed"]["floor_binds"]),
            "perTx": [{"hash": r["hash"], "to": r["to"], "selector": r["selector"], "gasUsed": r["observed"]["gas_used"],
                       "calldataBytes": r["calldataBytes"], "execution": r["observed"]["execution"],
                       "floorBinds": r["observed"]["floor_binds"],
                       "glamsterdamProjected": r["projected"]["gas_used_min"]} for r in rows],
        })
    if not blocks:
        failed.append("no landed block assembled")
    return {"tag": "MEASURED", "meta": meta, "landedInWindow": len(landed), "blocks": blocks}, failed


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rpc")
    ap.add_argument("--trace-rpc")
    ap.add_argument("--to", type=int)
    ap.add_argument("--window", type=int, default=9_000)
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--save")
    ap.add_argument("--replay")
    a = ap.parse_args(argv)
    if a.replay:
        with open(os.path.join(a.replay, "meta.json")) as f:
            meta = json.load(f)
        rpc = t.Rpc(None, None, a.replay)
        trace = t.Rpc(None, None, a.replay) if meta["traced"] else None
        out = a.replay
    else:
        if not (a.rpc and a.to and a.save):
            ap.error("--rpc, --to and --save are required unless --replay")
        meta = {"to": a.to, "window": a.window, "count": a.count, "traced": bool(a.trace_rpc)}
        os.makedirs(a.save, exist_ok=True)
        with open(os.path.join(a.save, "meta.json"), "w") as f:
            json.dump(meta, f, indent=1)
        rpc = t.Rpc(a.rpc, a.save, None)
        trace = t.Rpc(a.trace_rpc, a.save, None) if a.trace_rpc else None
        out = a.save
    doc, failed = build(rpc, trace, meta)
    path = os.path.join(out, "row.json")
    if a.replay:
        with open(path) as f:
            if json.load(f) != doc:
                failed.append("row.json differs from the rows re-derived from saved data")
    else:
        with open(path, "w") as f:
            json.dump(doc, f, indent=1)
    for b in doc["blocks"]:
        print(f"land block {b['landBlock']:,}: {b['transactions']} tx, {b['gasUsed']:,} gas (settle "
              f"{b['settleGas']:,}, land {b['landGas']:,}), calldata {b['calldataBytes']:,} B, Glamsterdam projected "
              f"{b['glamsterdamProjected']:,}, linked by trace {b['linkedByTrace']}")
    for m in failed:
        print("FAIL", m)
    print(f"tacit_blocks: {len(doc['blocks'])} blocks, {len(failed)} failures")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
