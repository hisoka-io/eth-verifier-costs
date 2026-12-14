#!/usr/bin/env python3
"""Offline checks of the itemized per-flow results and the verifier-alone rows (no network).

  0. Every itemized.json row is rebuilt from the raw saved trace (responses.json.gz) and must equal the stored row;
     each saved request traces the bundle transaction the row names, over the state its stateSha256 names.
  1. Every Glamsterdam trace: the client's regular counter (regularGasUsed or executionGasUsed) equals EIP-8037's
     block execution gas with EIP-7778, max(gasUsed + refund - stateGasUsed, EIP-7976 floor); gasUsed is post-refund.
  2. Every Glamsterdam state gas is a whole number of state bytes at EIP-8037's 1,530 gas per byte.
  3. Trace totals (rebuilt in check 0) equal the full eth_simulateV1 replay of the same network, recomputed here and
     not read from the stored matchesReplay flag (N of M; revealFreeze is the known exception: the replay ran it in
     its commit's block, the trace runs it at its own later block).
  4. The proof verifier's call frame costs the same on Osaka and on Glamsterdam, flow by flow.
  5. Each Howl verifier called alone (rows/verify_alone.py) costs, in execution, exactly its frame inside the flows,
     on every network.
  6. Rebuilding the itemized table from its inputs reproduces the committed itemized.json and itemized.md.
  7. MODEXP repricing: every MODEXP call in the Osaka traces costs its EIP-7883 price, and each traced call's
     mainnet replay gasUsed exceeds the rehearsal's own anvil (Prague) gasUsed by exactly the sum, over its MODEXP
     calls, of the EIP-7883 price minus the EIP-2565 price (revealFreeze excepted, as in check 3).

Usage: check_itemized.py --osaka <itemize dir> --glam <itemize dir> --table <itemized-table dir> --osaka-replay <dir>
                         --glam-replay <dir> --alone <rows/results/<run>-howl-ultrahonk>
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
from table import shape  # noqa: E402
from itemize_table import COST_PER_STATE_BYTE  # noqa: E402
from itemize import state_hash, trace_fields  # noqa: E402

MODEXP = "0x0000000000000000000000000000000000000005"

KNOWN_REPLAY_EXCEPTIONS = {"flows: revealFreeze (any sender)"}


def load(d: str, name: str) -> dict:
    with open(os.path.join(d, name)) as f:
        return json.load(f)


def raw(d: str, name: str) -> list:
    with gzip.open(os.path.join(d, name), "rt") as f:
        return json.load(f)


def rebuild(d: str, run: dict) -> list[str]:
    """Differences between a stored itemized.json and its raw saved requests and responses."""
    with gzip.open(os.path.join(HERE, "bundles", f"{run['network']}.json.gz"), "rt") as f:
        txs = json.load(f)["transactions"]
    reqs, resps = raw(d, "requests.json.gz"), raw(d, "responses.json.gz")
    if not len(reqs) == len(resps) == len(run["rows"]):
        return [f"{len(run['rows'])} rows, {len(reqs)} requests, {len(resps)} responses"]
    out = []
    for r, req, body in zip(run["rows"], reqs, resps):
        got = trace_fields(body)
        keys = [k for k, v in got.items() if r.get(k) != v]
        if keys:
            out.append(f"{r['name']}: {', '.join(keys)} differ from the raw trace")
        params = next(x for x in req["batch"] if x["id"] == 1)["params"]
        tx = txs[r["index"]]
        if params[0]["input"] != tx["input"] or params[0]["from"].lower() != tx["from"].lower():
            out.append(f"{r['name']}: the saved request does not carry bundle transaction {r['index']}")
        ov = params[2]["stateOverrides"]
        sh = ov["sha256"] if set(ov) == {"sha256"} else state_hash(ov)
        if sh != r["stateSha256"]:
            out.append(f"{r['name']}: request state {sh[:12]} is not the row's {r['stateSha256'][:12]}")
    return out


def modexp_price(rule: str, data: bytes) -> int:
    """MODEXP gas: EIP-2565 under Prague, EIP-7883 under Osaka."""
    bl, el, ml = (int.from_bytes(data[32 * i: 32 * (i + 1)], "big") for i in range(3))
    head = int.from_bytes(data[96 + bl: 96 + bl + min(el, 32)].ljust(min(el, 32), b"\0"), "big")
    top = max(head.bit_length() - 1, 0)
    words = (max(bl, ml) + 7) // 8
    if rule == "prague":
        it = max(top if el <= 32 else 8 * (el - 32) + top, 1)
        return max(200, words * words * it // 3)
    it = max(top if el <= 32 else 16 * (el - 32) + top, 1)
    return max(500, (16 if max(bl, ml) <= 32 else 2 * words * words) * it)


def modexp_frames(frame: dict, out: list[dict]) -> None:
    if (frame.get("to") or "").lower() == MODEXP:
        out.append(frame)
    for c in frame.get("calls", []) or []:
        modexp_frames(c, out)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("--osaka", "--glam", "--table", "--osaka-replay", "--glam-replay", "--alone"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    osk, glm = load(a.osaka, "itemized.json"), load(a.glam, "itemized.json")
    fails: list[str] = []

    for d, run in ((a.osaka, osk), (a.glam, glm)):
        diffs = rebuild(d, run)
        print(f"0. {run['network']} itemized.json rebuilt from the raw traces: "
              f"{'identical' if not diffs else f'{len(diffs)} differences'} ({len(run['rows'])} rows)")
        fails += [f"0 {run['network']} {x}" for x in diffs]

    g = glm["rows"]
    with gzip.open(os.path.join(a.glam, "responses.json.gz"), "rt") as f:
        refund = [int(b["result"].get("gasRefund", "0x0"), 16) for b in json.load(f)]
    grp = load(a.glam_replay, "replay.json")["rows"]
    trio = [(r, rf, t.floor_gas("glamsterdam", shape(grp[r["index"]]))) for r, rf in zip(g, refund)]
    bad = [r["name"] for r, rf, fl in trio
           if r["regularGasUsed"] != max(r["gasUsed"] + rf - r["stateGasUsed"], fl)]
    floored = [r["name"] for r, rf, fl in trio if r["regularGasUsed"] == fl]
    print(f"1. regular counter = max(gasUsed + refund - state, floor): {len(trio) - len(bad)} of {len(trio)}; "
          f"the EIP-7976 floor sets the execution dimension for {len(floored)} ({sum(1 for r, _, fl in trio if fl == r['gasUsed'])} "
          f"also in gasUsed)")
    fails += [f"1 {n}" for n in bad]

    bad = [r["name"] for r in g if r["stateGasUsed"] % COST_PER_STATE_BYTE]
    print(f"2. state gas a whole number of state bytes at {COST_PER_STATE_BYTE}: {len(g) - len(bad)} of {len(g)}")
    fails += [f"2 {n}" for n in bad]

    replays = {"osaka": load(a.osaka_replay, "replay.json")["rows"], "glamsterdam": grp}
    for net, run in (("osaka", osk), ("glamsterdam", glm)):
        rows = run["rows"]
        match = [replays[net][r["index"]]["gasUsed"] == r["gasUsed"] for r in rows]
        ok = sum(match)
        unexpected = [r["name"] for r, m in zip(rows, match) if not m and r["name"] not in KNOWN_REPLAY_EXCEPTIONS]
        stale = [r["name"] for r, m in zip(rows, match)
                 if r.get("matchesReplay") != m or r.get("replayGasUsed") != replays[net][r["index"]]["gasUsed"]]
        print(f"3. {net} trace totals equal the replay (recomputed): {ok} of {len(rows)} "
              f"(unexpected misses: {len(unexpected)}; stored flags that disagree: {len(stale)})")
        fails += [f"3 {net} {n}" for n in unexpected] + [f"3 {net} stored flag {n}" for n in stale]

    o_by = {r["index"]: r for r in osk["rows"]}
    pairs = [(o_by[r["index"]], r) for r in g if r["index"] in o_by and r["verifierCalls"]]
    bad = [gr["name"] for orow, gr in pairs
           if [v["gasUsed"] for v in orow["verifierCalls"]] != [v["gasUsed"] for v in gr["verifierCalls"]]]
    print(f"4. verifier frame equal on Osaka and Glamsterdam: {len(pairs) - len(bad)} of {len(pairs)} flows")
    fails += [f"4 {n}" for n in bad]

    alone = load(a.alone, "row.json")["rows"]
    with open(os.path.join(HERE, "..", "fixtures", "howl-ultrahonk", "manifest.json")) as f:
        manifest = json.load(f)
    frame_gas = {}
    for run in (osk, glm):
        for r in run["rows"]:
            for v in r["verifierCalls"]:
                frame_gas.setdefault(v["to"].lower(), set()).add(v["gasUsed"])
    bad = []
    for r in alone:
        want = frame_gas.get(manifest[r["statement"]]["verifier"].lower(), set())
        if want != {r["verifyExecution"]}:
            bad.append(f"{r['network']} {r['statement']}: alone {r['verifyExecution']} vs frames {sorted(want)}")
    print(f"5. verify() alone equals its in-flow frame: {len(alone) - len(bad)} of {len(alone)} (network x circuit)")
    fails += [f"5 {x}" for x in bad]

    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, "-B", os.path.join(HERE, "itemize_table.py"), "--osaka", a.osaka, "--glam",
                        a.glam, "--osaka-replay", a.osaka_replay, "--glam-replay", a.glam_replay, "--out", tmp],
                       check=True, capture_output=True)
        same = load(tmp, "itemized.json") == load(a.table, "itemized.json")
        with open(os.path.join(tmp, "itemized.md"), "rb") as f, open(os.path.join(a.table, "itemized.md"), "rb") as h:
            same_md = f.read() == h.read()
    print(f"6. rebuilt itemized table equals the committed one: json {same}, md {same_md}")
    if not same:
        fails.append("6 table differs")
    if not same_md:
        fails.append("6 itemized.md differs")

    orp = replays["osaka"]
    o_resp = raw(a.osaka, "responses.json.gz")
    priced, gap_ok, gap_n, counts = 0, 0, 0, {}
    for r, body in zip(osk["rows"], o_resp):
        fr: list[dict] = []
        if "result" in body:
            modexp_frames(body["result"], fr)
        want_gap = 0
        for f in fr:
            data = bytes.fromhex(f["input"][2:])
            if int(f["gasUsed"], 16) != modexp_price("osaka", data):
                fails.append(f"7 {r['name']}: MODEXP frame {int(f['gasUsed'], 16)} is not its EIP-7883 price")
            else:
                priced += 1
            want_gap += modexp_price("osaka", data) - modexp_price("prague", data)
        if r["name"] in KNOWN_REPLAY_EXCEPTIONS:
            continue
        gap_n += 1
        got_gap = orp[r["index"]]["gasUsed"] - orp[r["index"]]["anvilGasUsed"]
        if got_gap == want_gap:
            gap_ok += 1
            counts[(len(fr), got_gap)] = counts.get((len(fr), got_gap), 0) + 1
        else:
            fails.append(f"7 {r['name']}: mainnet - anvil {got_gap:+,}, MODEXP repricing {want_gap:+,}")
    by = "; ".join(f"{n} with {k} MODEXP calls: {g:+,}" for (k, g), n in sorted(counts.items()))
    print(f"7. MODEXP calls at their EIP-7883 price: {priced}; mainnet - anvil = MODEXP repricing: {gap_ok} of {gap_n} "
          f"({by})")

    print(f"check_itemized: {len(fails)} failures")
    for x in fails[:20]:
        print("  " + x)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
