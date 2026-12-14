#!/usr/bin/env python3
"""Parses the forge log of Howl's hash exit gas cases into JSON and checks each case's own arithmetic.

Each case logs its calldata bytes, the execution gas measured around the hashExit call (gasleft before and after),
21,000 + its calldata gas, and their sum as a transaction estimate. This script re-derives the calldata gas from the
calldata bytes under EIP-7623 (16 per non-zero byte is an upper bound: the log gives no zero/non-zero split, so the
check is 4 x bytes <= calldata gas <= 16 x bytes) and checks estimate = execution + 21,000 + calldata gas.

Usage: hash_exit_table.py <forge.log> <out.json>
"""
from __future__ import annotations

import json
import re
import sys


def main(log: str, out: str) -> int:
    text = open(log).read()
    cases = []
    for m in re.finditer(r"\[PASS\] (test_gas_\w+)\(\).*?\nLogs:\n  (.+?)\n    calldata bytes (\d+)\n"
                         r"    execution gas (\d+)\n    21000 \+ calldata gas (\d+)\n    transaction estimate (\d+)",
                         text, re.S):
        name, what, nbytes, ex, base_cd, est = m.groups()
        nbytes, ex, base_cd, est = int(nbytes), int(ex), int(base_cd), int(est)
        cd = base_cd - 21_000
        ok = est == ex + base_cd and 4 * nbytes <= cd <= 16 * nbytes
        cases.append({"test": name, "case": what, "calldataBytes": nbytes, "execution": ex, "calldataGas": cd,
                      "transactionEstimate": est, "arithmeticHolds": ok})
    with open(out, "w") as f:
        json.dump({"source": "Howl b17ae056 test/invariant/HashExit.t.sol, forge -vv", "cases": cases}, f, indent=1)
    for c in cases:
        print(f"{c['case']}: {c['calldataBytes']} B, execution {c['execution']:,}, estimate {c['transactionEstimate']:,}"
              f"{'' if c['arithmeticHolds'] else '  ARITHMETIC FAILS'}")
    return 0 if cases and all(c["arithmeticHolds"] for c in cases) else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: hash_exit_table.py <forge.log> <out.json>")
    sys.exit(main(sys.argv[1], sys.argv[2]))
