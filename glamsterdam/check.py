#!/usr/bin/env python3
"""Invariant checks over the per-flow replays; exit 0 only when every check holds.

Usage: check.py [--table <committed per-flow table dir>] <mainnet replay dir> <glamsterdam replay dir>...
  0. each replay.json is rebuilt from its raw request.json.gz, response.json.gz and head.json and the committed bundle
     (glamsterdam/bundles/<network>.json.gz): the request carries the bundle's transactions, and every row, the
     emptied addresses and the summary counts equal the rebuild
  1. every simulated transaction has status 1 on every network (one named exception, ALLOWED_REVERTS)
  2. EIP-2780: recomputing the table, the base term is exactly -6,000 per call and -29,000 per create
     (21,000 + 32,000 -> 12,000 + 12,000), counted independently from the replay rows
  3. the Glamsterdam execution change of each flow is identical on every Glamsterdam network (Sepolia, Hoodi)
  4. with --table: the per-flow table rebuilt from the replays equals the committed per-flow.json and per-flow.md
  5. per transaction, across the Glamsterdam networks: calldata length is identical for every transaction, execution
     (gasUsed minus intrinsic gas) is identical where the floor does not bind, and gasUsed is identical where it
     binds; so gasUsed differs only by the bundles' calldata byte mix (same length, different zero and non-zero bytes
     in chain-bound proofs, Safe owner signatures and deploy data)
  6. a further replay of a network already given (another block, endpoint or client) equals the first one in status
     and gasUsed for every transaction; the table and checks 2, 3 and 5 use the first replay of each network
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
import txcost as t  # noqa: E402
from replay import emptied_in, replay_rows  # noqa: E402
# A replay merges anvil blocks that share a second (eth_simulateV1 needs increasing times). revealFreeze needs a block
# after its commitFreeze (OutflowLedger.sol _revealFreeze: block.number > committedAt), and the rehearsal mined both
# in one second, so it reverts in a full replay. It is the only transaction allowed to.
ALLOWED_REVERTS = {"flows: revealFreeze (any sender)"}


def rebuild(d: str, stored: dict) -> list[str]:
    """Differences between a stored replay.json and its rebuild from the raw saved files."""
    with gzip.open(os.path.join(HERE, "bundles", f"{stored['network']}.json.gz"), "rt") as f:
        bundle = json.load(f)
    with gzip.open(os.path.join(d, "request.json.gz"), "rt") as f:
        request = json.load(f)
    with gzip.open(os.path.join(d, "response.json.gz"), "rt") as f:
        body = json.load(f)
    with open(os.path.join(d, "head.json")) as f:
        head = json.load(f)
    txs = bundle["transactions"]
    if stored["upto"]:
        cut = next(i for i, x in enumerate(txs) if stored["upto"] in (x.get("label") or ""))
        txs = txs[: cut + 1]
    out = []
    sent = [c for blk in request["params"][0]["blockStateCalls"] for c in blk["calls"]]
    if len(sent) != len(txs):
        return [f"request carries {len(sent)} calls, bundle {len(txs)}"]
    for i, (c, tx) in enumerate(zip(sent, txs)):
        want = (tx["from"].lower(), hex(tx["nonce"]), tx["input"], (tx["to"] or "").lower(), tx["value"])
        got = (c["from"].lower(), c["nonce"], c["input"], (c.get("to") or "").lower(), c["value"])
        if got != want:
            out.append(f"request call {i} is not bundle transaction {i}")
    if out:
        return out[:5]
    rule = t.rule_at(bundle["chainId"], bundle["blocks"][0]["timestamp"])
    rows = replay_rows(rule, txs, body)
    for i, (got, have) in enumerate(zip(rows, stored["rows"])):
        if got != have:
            keys = sorted(k for k in set(got) | set(have) if got.get(k) != have.get(k))
            out.append(f"row {i} ({have.get('label') or have.get('step')}): {', '.join(keys)} differ from the raw response")
    if len(rows) != len(stored["rows"]):
        out.append(f"{len(stored['rows'])} stored rows, {len(rows)} rebuilt")
    summary = {"chainId": bundle["chainId"], "rule": rule, "baseBlock": int(head["number"], 16),
               "baseTime": int(head["timestamp"], 16), "transactions": len(rows),
               "statusOk": sum(1 for r in rows if r["status"] == 1), "emptiedAddresses": emptied_in(request)}
    out += [f"{k}: stored {stored[k]!r}, rebuilt {v!r}" for k, v in summary.items() if stored[k] != v]
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", help="committed per-flow table dir (per-flow.json, per-flow.md) to compare")
    ap.add_argument("dirs", nargs="+")
    a = ap.parse_args(argv)
    if len(a.dirs) < 2:
        sys.exit("usage: check.py [--table <dir>] <mainnet replay dir> <glamsterdam replay dir>...")
    dirs = a.dirs
    base = dirs[0]
    glams, repeats, seen = [], [], {}
    fails = []
    loaded = {}
    for d in dirs:
        with open(os.path.join(d, "replay.json")) as f:
            r = json.load(f)
        loaded[d] = r
        diffs = rebuild(d, r)
        print(f"0. {r['network']}: replay.json rebuilt from the raw request and response: "
              f"{'identical' if not diffs else f'{len(diffs)} differences'} ({len(r['rows'])} rows, "
              f"{len(r['emptiedAddresses'])} emptied addresses)")
        fails += [f"{r['network']}: {x}" for x in diffs]
        bad = [x for x in r["rows"] if x["status"] != 1 and (x["label"] or "") not in ALLOWED_REVERTS]
        if bad:
            fails.append(f"{r['network']}: {len(bad)} transactions not status 1")
        if d == base:
            continue
        if r["network"] in seen:
            repeats.append((seen[r["network"]], d))
        else:
            seen[r["network"]] = d
            glams.append(d)
    for first, again in repeats:
        a_rows, b_rows = loaded[first]["rows"], loaded[again]["rows"]
        diff = [i for i, (x, y) in enumerate(zip(a_rows, b_rows))
                if (x["status"], x["gasUsed"]) != (y["status"], y["gasUsed"])]
        if len(a_rows) != len(b_rows) or diff:
            fails.append(f"{again}: differs from {first} in {len(diff)} transactions (first {diff[:5]})")
        print(f"6. {loaded[again]['network']} base {loaded[again]['baseBlock']} equals base {loaded[first]['baseBlock']} "
              f"in {len(a_rows) - len(diff)} of {len(a_rows)} transactions (status and gasUsed)")
    for i, ga in enumerate(glams):
        for gb in glams[i + 1:]:
            ra, rb = loaded[ga]["rows"], loaded[gb]["rows"]
            same_len = same_ex = same_floor = 0
            for k, (x, y) in enumerate(zip(ra, rb)):
                if x["calldataBytes"] != y["calldataBytes"]:
                    fails.append(f"transaction {k} ({x['label'] or x['step']}): {loaded[ga]['network']} and "
                                 f"{loaded[gb]['network']} differ in calldata length ({x['calldataBytes']:,} and "
                                 f"{y['calldataBytes']:,} bytes)")
                else:
                    same_len += 1
                if x["split"]["floor_binds"] or y["split"]["floor_binds"]:
                    ok = x["gasUsed"] == y["gasUsed"]
                    same_floor += ok
                else:
                    ok = x["split"]["execution"] == y["split"]["execution"]
                    same_ex += ok
                if not ok:
                    fails.append(f"transaction {k} ({x['label'] or x['step']}): {loaded[ga]['network']} and "
                                 f"{loaded[gb]['network']} differ beyond the calldata byte mix")
            equal = sum(1 for x, y in zip(ra, rb) if x["gasUsed"] == y["gasUsed"])
            if len(ra) != len(rb):
                fails.append(f"{loaded[ga]['network']} has {len(ra)} transactions, {loaded[gb]['network']} {len(rb)}")
            print(f"5. {loaded[ga]['network']} against {loaded[gb]['network']}: calldata length identical in {same_len}, "
                  f"execution identical in {same_ex}, "
                  f"floor-bound gasUsed identical in {same_floor}, of {len(ra)}; gasUsed identical in {equal}")
    with tempfile.TemporaryDirectory() as tmp:
        cmd = [sys.executable, "-B", os.path.join(HERE, "table.py"), "--base", base, "--out", tmp]
        for g in glams:
            cmd += ["--glam", g]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
        with open(os.path.join(tmp, "per-flow.json")) as f:
            table = json.load(f)
        if a.table:
            for name in ("per-flow.json", "per-flow.md"):
                with open(os.path.join(tmp, name), "rb") as f, open(os.path.join(a.table, name), "rb") as g:
                    same = f.read() == g.read()
                print(f"4. rebuilt {name} equals the committed one: {same}")
                if not same:
                    fails.append(f"{name} differs from the committed table")
    rows = loaded[base]["rows"]
    deploy = [x for x in rows if x["step"] == "deploy"]
    want_deploy = sum(-29_000 if x["create"] else -6_000 for x in deploy)
    for r in table["rows"]:
        want = want_deploy if r["flow"].startswith("deploy") else -6_000
        for g in table["glam"]:
            got = r[f"delta_{g['network']}"]["base_2780"]
            if got != want:
                fails.append(f"{r['flow']} on {g['network']}: EIP-2780 term {got:+,}, want {want:+,}")
        execs = {g["network"]: r[f"delta_{g['network']}"]["execution"] for g in table["glam"]}
        if len(set(execs.values())) != 1:
            fails.append(f"{r['flow']}: execution change differs across Glamsterdam networks {execs}")
    n = len(table["rows"])
    print(f"{n} flows, {len(dirs)} replays; deploy: {sum(1 for x in deploy if x['create'])} creates of {len(deploy)}")
    for f_ in fails:
        print("FAIL", f_)
    print(f"{len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
