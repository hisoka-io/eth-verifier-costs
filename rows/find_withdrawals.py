#!/usr/bin/env python3
"""Picks the latest withdrawal transactions of a pool from its own event log, for a txcost row.

One eth_getLogs call (saved, request and response) over a block window ending at --to, filtered by the pool address and
the event signature; prints the hashes of the latest --count distinct transactions, newest first. Only transaction
hashes are used: rows report gas, calldata and the floor-versus-execution split of each transaction, nothing else.

Usage: find_withdrawals.py --rpc <url> --address <pool> --event "<signature>" --to <block> --window <blocks>
                           --count <n> --save <dir>
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "txcost"))
import txcost as t  # noqa: E402


def topic(signature: str) -> str:
    return subprocess.run(["cast", "keccak", signature], capture_output=True, text=True, check=True).stdout.strip()


def latest_hashes(logs: list[dict], count: int) -> list[str]:
    """The latest `count` distinct transactions of an event log, newest first; build_table.py re-derives with it."""
    order: list[tuple[int, int, str]] = sorted({(int(x["blockNumber"], 16), int(x["transactionIndex"], 16),
                                                 x["transactionHash"]) for x in logs}, reverse=True)
    return list(dict.fromkeys(h for _, _, h in order))[:count]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", required=True)
    ap.add_argument("--address", required=True)
    ap.add_argument("--event", required=True)
    ap.add_argument("--to", type=int, required=True)
    ap.add_argument("--window", type=int, default=9_000)
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--save", required=True)
    a = ap.parse_args(argv)
    rpc = t.Rpc(a.rpc, a.save, None)
    logs = rpc.call("eth_getLogs", [{"address": a.address, "topics": [topic(a.event)],
                                     "fromBlock": hex(a.to - a.window + 1), "toBlock": hex(a.to)}], "logs")
    hashes = latest_hashes(logs, a.count)
    print(f"{len(logs)} events in [{a.to - a.window + 1}, {a.to}], latest {len(hashes)} transactions:", file=sys.stderr)
    print(" ".join(hashes))
    return 0 if hashes else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
