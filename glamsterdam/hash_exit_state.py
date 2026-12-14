#!/usr/bin/env python3
"""Turns the hash exit state dumps (patch-hash-exit-dump.sh) into the pre-state file itemize.py reads.

For each case, <dump dir>/<chain>-<case>.state.json is forge's whole state right before the measured hashExit call
(vm.dumpState), <chain>-<case>.extra.json the code of the linked libraries the dump leaves out, and
<chain>-<case>.call.json the call itself. Each becomes one flow: the call from the test's address
to the pool proxy, at the case's block number and time, with that state.

Usage: hash_exit_state.py --dumps <dir> --chain <id> --out <prestate.json.gz>
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import os
import sys

CASES = {  # forge test suffix -> the case label its log prints
    "key_first_exit_depth20": "key owner, exit of a new address, depth 20",
    "key_first_exit_depth32": "key owner, exit of a new address, depth 32",
    "key_first_exit_worst_scalar_depth32": "key owner, exit of a new address, scalar with 253 set bits, depth 32",
    "key_later_note_depth20": "key owner, later note of the address, depth 20",
    "key_later_note_depth32": "key owner, later note of the address, depth 32",
    "account_first_exit_depth20": "keystore-account owner, exit of a new address, depth 20",
    "account_first_exit_depth32": "keystore-account owner, exit of a new address, depth 32",
    "bound_payout_depth32": "group note, payout bound, depth 32",
}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dumps", required=True)
    ap.add_argument("--chain", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    flows = []
    for i, (case, label) in enumerate(CASES.items()):
        base = os.path.join(a.dumps, f"{a.chain}-{case}")
        with open(base + ".call.json") as f:
            call = json.load(f)
        with open(base + ".state.json") as f:
            state = json.load(f)
        if call["chainId"] != a.chain:
            sys.exit(f"{case}: dumped at chain id {call['chainId']}, expected {a.chain}")
        for acct in state.values():
            if isinstance(acct.get("storage"), str):
                acct["storage"] = json.loads(acct["storage"])
        if os.path.exists(base + ".extra.json"):
            with open(base + ".extra.json") as f:
                for addr, code in json.load(f).items():
                    state.setdefault(addr.lower(), {"nonce": "0x1", "balance": "0x0", "code": code, "storage": {}})
        flows.append({"index": i, "label": label, "step": "hash exit", "name": f"hash exit: {label}",
                      "block": call["number"], "timestamp": call["timestamp"],
                      "tx": {"from": call["from"].lower(), "to": call["to"].lower(), "nonce": 0, "gas": 16_777_216,
                             "value": "0x0", "input": call["input"], "created": []},
                      "prestate": {k.lower(): v for k, v in state.items()}})
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with gzip.open(a.out, "wt") as f:
        json.dump({"chainId": a.chain, "source": "forge vm.dumpState, Howl b17ae056 HashExit.t.sol", "flows": flows}, f)
    print(f"{len(flows)} hash exit cases -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
