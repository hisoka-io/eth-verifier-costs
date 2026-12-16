#!/usr/bin/env python3
"""Row runner: a verifier contract called alone, in a state override of a read-only eth_simulateV1 call.

For every <statement>.runtime.hex / <statement>.calldata.hex pair in a fixture directory, the runtime code is placed at
a fixed address by state override (nothing is deployed or signed) and verify() is called twice: with the honest
calldata, which must return true, and with its last byte flipped, which must be rejected (false, or a revert). The
gasUsed of the honest call is split by txcost into intrinsic and verify() execution under the network's rules.

Usage: verify_alone.py --fixtures <dir> --row <row id> --rpc <url> [--rpc <url> ...] --out <dir> [--block <number>]
       verify_alone.py --fixtures <dir> --check <out dir>
Writes <out>/<network>/<statement>-{honest,tampered}.{request,response}.json, <out>/<network>/head.* and <out>/row.json.
--check (offline) rebuilds row.json from the saved requests and responses (plain or .gz): each saved request must carry
the fixture's runtime code and calldata (tampered: last byte flipped), and every rebuilt row must equal the stored one.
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

TARGET = "0x00000000000000000000000000000000000b1500"
SENDER = "0x00000000000000000000000000000000000c0de0"


def simulate(rpc: t.Rpc, code: str, calldata: str, tag: str, block: str = "latest") -> dict:
    res = rpc.call("eth_simulateV1", [{"blockStateCalls": [{
        "stateOverrides": {TARGET: {"code": code}},
        "calls": [{"from": SENDER, "to": TARGET, "input": calldata, "gas": hex(16_777_216)}]}],
        "validation": False}, block], tag)
    return res[0]


def returns_true(call: dict) -> bool:
    return call["status"] == "0x1" and int(call.get("returnData") or "0x0", 16) == 1


def tampered_calldata(cd: str) -> str:
    return cd[:-2] + ("00" if cd[-2:] != "00" else "01")


def row_of(net: str, rule: str, stmt: str, cd: str, honest: dict, tampered: dict) -> dict:
    """One row from the honest and tampered eth_simulateV1 block results; --check rebuilds row.json with it."""
    h, x = honest["calls"][0], tampered["calls"][0]
    used = int(h["gasUsed"], 16)
    s = t.shape_of({"input": cd, "to": TARGET, "from": SENDER, "value": "0x0"})
    sp = t.split(rule, s, used)
    return {
        "network": net, "rule": rule, "block": int(honest["number"], 16), "statement": stmt,
        "gasUsed": used, "calldataBytes": s.calldata_bytes, "zeroBytes": s.zero_bytes,
        "intrinsic": sp.intrinsic, "verifyExecution": sp.execution, "floorBinds": sp.floor_binds,
        "honestReturnsTrue": returns_true(h), "tamperedRejected": not returns_true(x),
        "tamperedReturns": x.get("returnData"), "tamperedStatus": x["status"],
    }


def fixture(fixtures: str, stmt: str) -> tuple[str, str]:
    with open(os.path.join(fixtures, f"{stmt}.runtime.hex")) as f:
        code = f.read().strip()
    with open(os.path.join(fixtures, f"{stmt}.calldata.hex")) as f:
        cd = f.read().strip()
    return (code if code.startswith("0x") else "0x" + code), cd


def statements_in(fixtures: str) -> list[str]:
    found = sorted(os.path.basename(p)[: -len(".runtime.hex")] for p in glob.glob(os.path.join(fixtures, "*.runtime.hex")))
    if not found:
        raise SystemExit(f"no *.runtime.hex fixtures in {fixtures}")
    return found


def saved(d: str, tag: str, kind: str) -> dict:
    p = os.path.join(d, f"{tag}.{kind}.json")
    if os.path.exists(p + ".gz"):
        with gzip.open(p + ".gz", "rt") as f:
            return json.load(f)
    with open(p) as f:
        return json.load(f)


def check(fixtures: str, out: str) -> int:
    with open(os.path.join(out, "row.json")) as f:
        stored = json.load(f)["rows"]
    by_name = {v["name"]: k for k, v in t.FORKS.items()}
    nets = sorted({r["network"] for r in stored})
    fails, rows = [], []
    for net in nets:
        d = os.path.join(out, net)
        head = saved(d, "head", "response")["result"]
        rule = t.rule_at(by_name[net], int(head["timestamp"], 16))
        for stmt in statements_in(fixtures):
            code, cd = fixture(fixtures, stmt)
            res = {}
            for kind, data in (("honest", cd), ("tampered", tampered_calldata(cd))):
                req = saved(d, f"{stmt}-{kind}", "request")["params"][0]["blockStateCalls"][0]
                if req["stateOverrides"] != {TARGET: {"code": code}} or req["calls"][0]["input"] != data:
                    fails.append(f"{net} {stmt}-{kind}: saved request is not the fixture's code and calldata")
                res[kind] = saved(d, f"{stmt}-{kind}", "response")["result"][0]
            rows.append(row_of(net, rule, stmt, cd, res["honest"], res["tampered"]))
    key = {(r["network"], r["statement"]): r for r in stored}
    for r in rows:
        have = key.get((r["network"], r["statement"]))
        if have != r:
            diff = sorted(k for k in r if (have or {}).get(k) != r[k])
            fails.append(f"{r['network']} {r['statement']}: {', '.join(diff)} differ from the raw responses")
    if len(rows) != len(stored):
        fails.append(f"{len(stored)} stored rows, {len(rows)} rebuilt")
    if not all(r["honestReturnsTrue"] and r["tamperedRejected"] for r in rows):
        fails.append("an honest proof did not return true or a tampered one was not rejected")
    print(f"verify_alone --check {out}: {len(rows)} rows rebuilt from the raw responses, {len(fails)} failures")
    for x in fails:
        print("  FAIL " + x)
    return 1 if fails else 0


def run(fixtures: str, row_id: str, urls: list[str], out: str, block: int | None = None) -> int:
    statements = statements_in(fixtures)
    rows = []
    for url in urls:
        chain = int(t.Rpc(url, None, None).call("eth_chainId", [], "c"), 16)
        net = t.FORKS[chain]["name"]
        rpc = t.Rpc(url, os.path.join(out, net), None)
        head = rpc.call("eth_getBlockByNumber", [hex(block) if block is not None else "latest", False], "head")
        rule = t.rule_at(chain, int(head["timestamp"], 16))
        for stmt in statements:
            code, cd = fixture(fixtures, stmt)
            bad = tampered_calldata(cd)
            honest = simulate(rpc, code, cd, f"{stmt}-honest", head["number"] if block is not None else "latest")
            tampered = simulate(rpc, code, bad, f"{stmt}-tampered", head["number"] if block is not None else "latest")
            rows.append(row_of(net, rule, stmt, cd, honest, tampered))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "row.json"), "w") as f:
        json.dump({"row": row_id, "tag": "MEASURED", "rows": rows}, f, indent=1)
    for r in rows:
        print(f"{r['network']:8} {r['rule']:12} {r['statement']:18} gasUsed {r['gasUsed']:>9,} calldata "
              f"{r['calldataBytes']} B verify execution {r['verifyExecution']:,} honest {r['honestReturnsTrue']} "
              f"tampered rejected {r['tamperedRejected']}")
    return 0 if all(r["honestReturnsTrue"] and r["tamperedRejected"] for r in rows) else 1


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fixtures", required=True)
    ap.add_argument("--row")
    ap.add_argument("--rpc", action="append")
    ap.add_argument("--out")
    ap.add_argument("--check", metavar="OUT", help="offline: rebuild OUT/row.json from its saved responses")
    ap.add_argument("--block", type=int, help="simulate on top of this block (default: the latest)")
    a = ap.parse_args(argv)
    if a.check:
        return check(a.fixtures, a.check)
    if not (a.row and a.rpc and a.out):
        ap.error("--row, --rpc and --out are required unless --check is given")
    return run(a.fixtures, a.row, a.rpc, a.out, a.block)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
