#!/usr/bin/env python3
"""Derive every probe's expected gasUsed from the EIP formulas and compare with the saved raw probe responses.

Usage: check.py <probe out dir>...     exit 0 only when every probe matches its derivation.
Each summary.json is first rebuilt from the raw files (head.*.response.json, <probe>.request.json and
<probe>.response.json): every request must be the probe probe.py defines for that head, and the rebuilt summary must
equal the stored one. The derivation then runs on the rebuilt rows.
Prague side: EIP-2028 calldata, EIP-7623 floor, EIP-2929 cold access, EIP-2200/3529 SSTORE, 200 gas per code byte,
EIP-170 size limit. Glamsterdam side: EIP-2780 base, EIP-7976 floor, EIP-8037 state gas (CPSB 1,530), EIP-8038
access costs, EIP-7954 size limit. Texts pinned in SOURCES.md.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe import probes, summary_row  # noqa: E402

CPSB = 1_530
STATE_BYTES_PER_NEW_ACCOUNT = 120
STATE_BYTES_PER_STORAGE_SET = 64
PUSH = 3
CODE_DEPOSIT_LEGACY = 200
KECCAK_WORD = 6


def mem_cost(n_bytes: int) -> int:
    w = (n_bytes + 31) // 32
    return 3 * w + w * w // 512


def call_gas(rule: str, data: bytes) -> int:
    zero = data.count(0)
    s = t.TxShape(zero, len(data) - zero, False, False, False, 0, 0, 0)
    return max(t.intrinsic_gas(rule, s), t.floor_gas(rule, s))


def create_gas(rule: str, n: int) -> int | None:
    """gasUsed of a create whose initcode returns n zero bytes; None when the size limit rejects it."""
    limit = 65_536 if rule == "glamsterdam" else 24_576
    if n > limit:
        return None
    initcode = bytes.fromhex("62" + n.to_bytes(3, "big").hex() + "6000f3")
    zero = initcode.count(0)
    s = t.TxShape(zero, len(initcode) - zero, True, False, False, 0, 0, 0)
    execution = 2 * PUSH + mem_cost(n)  # PUSH3, PUSH1, RETURN (0) plus memory expansion
    if rule == "glamsterdam":
        deposit = KECCAK_WORD * ((n + 31) // 32) + (STATE_BYTES_PER_NEW_ACCOUNT + n) * CPSB
    else:
        deposit = CODE_DEPOSIT_LEGACY * n
    return max(t.intrinsic_gas(rule, s) + execution + deposit, t.floor_gas(rule, s))


def sstore_gas(rule: str, fresh: bool) -> int:
    base = t.intrinsic_gas(rule, t.TxShape(0, 0, False, False, False, 0, 0, 0))
    pushes = 2 * PUSH
    if rule == "glamsterdam":
        # EIP-8038: cold slot access 2,100 + write 10,000 (existing slot: 12,100 total); EIP-8037: new slot state gas.
        op = 12_100 + (STATE_BYTES_PER_STORAGE_SET * CPSB if fresh else 0)
    else:
        op = 2_100 + (20_000 if fresh else 2_900)
    return base + pushes + op


def expected(rule: str) -> dict[str, int | None]:
    return {
        "base": call_gas(rule, b""),
        "floor-nonzero": call_gas(rule, b"\xff" * 1000),
        "floor-zero": call_gas(rule, b"\x00" * 1000),
        "create-24576": create_gas(rule, 24_576),
        "create-24577": create_gas(rule, 24_577),
        "create-65536": create_gas(rule, 65_536),
        "create-65537": create_gas(rule, 65_537),
        "sstore-fresh": sstore_gas(rule, True),
        "sstore-update": sstore_gas(rule, False),
    }


def body(out_dir: str, tag: str, kind: str) -> dict:
    with open(os.path.join(out_dir, f"{tag}.{kind}.json")) as f:
        return json.load(f)


def rebuild(out_dir: str) -> tuple[dict, list[str]]:
    """The summary rebuilt from the raw saved responses, and its differences from the stored summary.json."""
    with open(os.path.join(out_dir, "summary.json")) as f:
        stored = json.load(f)
    chain_id = int(body(out_dir, "head.chainId", "response")["result"], 16)
    head = body(out_dir, "head.block", "response")["result"]
    number, ts, limit = int(head["number"], 16), int(head["timestamp"], 16), int(head["gasLimit"], 16)
    diffs = []
    times = set()
    rows = []
    sim_time = stored.get("simulatedTime")
    rule = t.rule_at(chain_id, sim_time if sim_time else ts)
    for p in probes(rule == "glamsterdam", limit):
        req = body(out_dir, p["name"], "request")
        bsc = req["params"][0]["blockStateCalls"][0]
        if req["method"] != "eth_simulateV1" or bsc["calls"] != [p["call"]] or req["params"][1] != head["number"] \
                or bsc.get("stateOverrides") != p.get("overrides"):
            diffs.append(f"{p['name']}: saved request is not the probe probe.py defines for this head")
        times.add(int(bsc["blockOverrides"]["time"], 16) if "blockOverrides" in bsc else None)
        rows.append(summary_row(p["name"], p["call"], body(out_dir, p["name"], "response")["result"]))
    if times != {sim_time}:
        diffs.append(f"simulated time in the requests {sorted(times, key=str)} is not the summary's {sim_time}")
    rebuilt = {"chainId": chain_id, "network": t.FORKS[chain_id]["name"], "block": number, "timestamp": ts,
               "blockGasLimit": limit, "ruleByTimestamp": rule, "rows": rows}
    diffs += [f"{k}: stored {stored.get(k)!r}, rebuilt {v!r}" for k, v in rebuilt.items() if stored.get(k) != v]
    return rebuilt, diffs


def check(out_dir: str) -> list[str]:
    s, diffs = rebuild(out_dir)
    print(f"{out_dir}: summary rebuilt from the raw responses: {'identical' if not diffs else 'DIFFERS'}")
    for d in diffs:
        print(f"  MISMATCH {d}")
    bad = list(diffs)
    want = expected(s["ruleByTimestamp"])
    for r in s["rows"]:
        w = want[r["probe"]]
        if w is None:
            ok, text = r["status"] == 0, "size-limit failure"
        elif w > r["gasLimitSent"]:
            # The derived cost exceeds the gas the probe could send (the block gas limit bounds tx.gas, EIP-8037).
            ok, text = r["status"] == 0, f"out of gas (needs {w:,} > {r['gasLimitSent']:,} sent)"
        else:
            ok, text = r["status"] == 1 and r["gasUsed"] == w, f"1/{w:,}"
        line = f"{s['network']:8} {s['ruleByTimestamp']:12} {r['probe']:14} got {r['status']}/{r['gasUsed']:>11,} " \
               f"want {text}  {'ok' if ok else 'MISMATCH'}"
        print(line)
        if not ok:
            bad.append(line)
    return bad


if __name__ == "__main__":
    failures = [b for d in sys.argv[1:] for b in check(d)]
    print(f"{len(failures)} mismatches")
    sys.exit(1 if failures else 0)
