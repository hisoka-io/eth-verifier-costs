#!/usr/bin/env python3
"""Minimal read-only eth_simulateV1 probes of the gas rules a network runs.

Each probe is one simulated call from an unfunded sender with validation off, on top of the endpoint's latest block:
  base           empty call to an empty account                          EIP-2780 base (15,000) vs 21,000
  floor-nonzero  1,000 non-zero calldata bytes to an empty account       EIP-7976 64/byte vs EIP-7623 10/token
  floor-zero     1,000 zero calldata bytes to an empty account           EIP-7976 prices zero bytes like non-zero
  create-24576   initcode returning 24,576 zero bytes (EIP-170 maximum) code deposit: 200/byte vs EIP-8037 state gas
  create-24577   one byte above EIP-170                                  fails before EIP-7954, succeeds after
  create-65536   EIP-7954 maximum                                        fails before EIP-7954, succeeds after
  create-65537   one byte above EIP-7954                                 fails everywhere
  sstore-fresh   SSTORE 0 -> 1 on a cold, empty slot                     20,000 + 2,100 vs EIP-8037/8038
  sstore-update  SSTORE 2 -> 1 on a cold, set slot                       2,900 + 2,100 vs EIP-8038

Usage: probe.py --rpc <url> --out <dir> [--time <unix seconds>] [--block <number>]
Writes <dir>/<probe>.request.json and .response.json, <dir>/head.*.json and <dir>/summary.json.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

SENDER = "0x00000000000000000000000000000000c0ffee01"
EMPTY = "0x00000000000000000000000000000000c0ffee02"
STORE = "0x00000000000000000000000000000000c0ffee03"
PRE_CAP = 16_777_216  # EIP-7825 per-transaction gas cap


def initcode_returning(n: int) -> str:
    """PUSH3 n, PUSH1 0, RETURN: deploys n zero bytes."""
    return "0x62" + n.to_bytes(3, "big").hex() + "6000f3"


def probes(glam: bool, block_gas_limit: int) -> list[dict]:
    big = block_gas_limit - 1_000_000 if glam else PRE_CAP
    sstore_code = "0x600160005500"  # PUSH1 1, PUSH1 0, SSTORE, STOP
    return [
        {"name": "base", "call": {"from": SENDER, "to": EMPTY, "gas": hex(PRE_CAP)}},
        {"name": "floor-nonzero", "call": {"from": SENDER, "to": EMPTY, "gas": hex(PRE_CAP),
                                           "input": "0x" + "ff" * 1000}},
        {"name": "floor-zero", "call": {"from": SENDER, "to": EMPTY, "gas": hex(PRE_CAP), "input": "0x" + "00" * 1000}},
        {"name": "create-24576", "call": {"from": SENDER, "gas": hex(big), "input": initcode_returning(24_576)}},
        {"name": "create-24577", "call": {"from": SENDER, "gas": hex(big), "input": initcode_returning(24_577)}},
        {"name": "create-65536", "call": {"from": SENDER, "gas": hex(big), "input": initcode_returning(65_536)}},
        {"name": "create-65537", "call": {"from": SENDER, "gas": hex(big), "input": initcode_returning(65_537)}},
        {"name": "sstore-fresh", "call": {"from": SENDER, "to": STORE, "gas": hex(PRE_CAP)},
         "overrides": {STORE: {"code": sstore_code}}},
        {"name": "sstore-update", "call": {"from": SENDER, "to": STORE, "gas": hex(PRE_CAP)},
         "overrides": {STORE: {"code": sstore_code, "state": {"0x" + "00" * 32: "0x" + "00" * 31 + "02"}}}},
    ]


def summary_row(name: str, call: dict, result: list) -> dict:
    """The summary row of one probe from its eth_simulateV1 result; check.py rebuilds summary.json with it."""
    c = result[0]["calls"][0]
    return {"probe": name, "status": int(c["status"], 16), "gasUsed": int(c["gasUsed"], 16),
            "error": (c.get("error") or {}).get("message"), "gasLimitSent": int(call["gas"], 16)}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--time", type=int, help="simulate the probe block at this timestamp (default: the next block)")
    ap.add_argument("--block", type=int, help="probe on top of this block (default: the latest)")
    a = ap.parse_args(argv)
    rpc = t.Rpc(a.rpc, a.out, None)
    chain_id = int(rpc.call("eth_chainId", [], "head.chainId"), 16)
    head = rpc.call("eth_getBlockByNumber", [hex(a.block) if a.block is not None else "latest", False], "head.block")
    number, ts, limit = int(head["number"], 16), int(head["timestamp"], 16), int(head["gasLimit"], 16)
    rule = t.rule_at(chain_id, a.time if a.time else ts)
    rows = []
    for p in probes(rule == "glamsterdam", limit):
        state_call = {"calls": [p["call"]]}
        if a.time:
            state_call["blockOverrides"] = {"time": hex(a.time)}
        if "overrides" in p:
            state_call["stateOverrides"] = p["overrides"]
        res = rpc.call("eth_simulateV1", [{"blockStateCalls": [state_call], "validation": False}, head["number"]],
                       p["name"])
        rows.append(summary_row(p["name"], p["call"], res))
    summary = {"chainId": chain_id, "network": t.FORKS[chain_id]["name"], "block": number, "timestamp": ts,
               "blockGasLimit": limit, "simulatedTime": a.time, "ruleByTimestamp": rule,
               "client": rpc.call("web3_clientVersion", [], "head.client"), "rows": rows}
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
