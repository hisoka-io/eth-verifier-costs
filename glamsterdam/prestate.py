#!/usr/bin/env python3
"""Rebuilds a rehearsal bundle's chain on a fresh local anvil and saves the pre-state of every labelled transaction.

The bundle (glamsterdam/bundles/<network>.json.gz) holds every transaction of Howl's local rehearsal with its block
number and timestamp. This script starts anvil 1.3.2 at the bundle's chain id with automine off, replays every
transaction from the same sender, at the same nonce, in the same block, at the same timestamp, and checks that each
receipt's status and gasUsed equal the rehearsal's own (so the rebuilt chain is the rehearsal chain). Right before the
block of each labelled flow and each deploy transaction is mined (every block holds one transaction), it saves the whole chain state from
anvil_dumpState: every account's balance, nonce, code and storage. (anvil 1.3.2 returns an empty prestateTracer
result, so the full state is taken instead.) itemize.py replays one transaction on a public endpoint from that state. Nothing leaves the machine; the anvil runs on a local port and is stopped on exit.

Usage: prestate.py --bundle <bundle.json[.gz]> --port <31500-31999> --out <dir>
Writes <dir>/prestate.json.gz: {"chainId", "flows": [{"index", "label", "tx", "block", "timestamp", "prestate"}]},
where prestate maps every account to {nonce, balance, code, storage}.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import subprocess
import sys
import time
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

ANVIL_VERSION = "1.3.2"
BALANCE = hex(10**24)


def load(path: str) -> dict:
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as f:
        return json.load(f)


def wanted(tx: dict) -> bool:
    """Labelled flows, and every transaction of the deploy step."""
    return bool(tx.get("label")) or tx.get("step") == "deploy"


def start_anvil(port: int, chain_id: int, genesis_time: int, log: str) -> subprocess.Popen:
    version = subprocess.run(["anvil", "--version"], capture_output=True, text=True, check=True).stdout
    if f"anvil Version: {ANVIL_VERSION}-" not in version:
        sys.exit(f"anvil {ANVIL_VERSION} expected, found: {version.splitlines()[0]}")
    proc = subprocess.Popen(
        ["anvil", "--port", str(port), "--chain-id", str(chain_id), "--no-mining", "--timestamp", str(genesis_time),
         "--gas-limit", "30000000", "--base-fee", "0", "--silent"],
        stdout=open(log, "w"), stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            t.post_json(url, {"jsonrpc": "2.0", "id": 1, "method": "eth_chainId", "params": []}, timeout=2, tries=1)
            return proc
        except Exception:  # noqa: BLE001 - anvil still starting
            time.sleep(0.1)
    proc.kill()
    sys.exit(f"anvil did not start on port {port}; see {log}")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if not 31500 <= a.port <= 31999:
        sys.exit("use a port in 31500-31999")
    bundle = load(a.bundle)
    os.makedirs(a.out, exist_ok=True)
    blocks = {b["number"]: b for b in bundle["blocks"]}
    by_block: dict[int, list[dict]] = {}
    for i, tx in enumerate(bundle["transactions"]):
        tx["index"] = i
        by_block.setdefault(tx["block"], []).append(tx)
    first_ts = bundle["blocks"][0]["timestamp"]
    proc = start_anvil(a.port, bundle["chainId"], first_ts - 1, os.path.join(a.out, "anvil.log"))
    print(f"anvil pid {proc.pid} on port {a.port}, chain id {bundle['chainId']}", flush=True)
    rpc = t.Rpc(f"http://127.0.0.1:{a.port}", None, None)
    try:
        for addr, code in bundle["safeStackCode"].items():
            rpc.call("anvil_setCode", [addr, code], "setCode")
        senders = sorted({tx["from"] for tx in bundle["transactions"]})
        for s in senders:
            rpc.call("anvil_impersonateAccount", [s], "imp")
            rpc.call("anvil_setBalance", [s, BALANCE], "bal")
        head = 0
        hashes: dict[int, str] = {}
        states: dict[int, dict] = {}
        for n in sorted(by_block):
            ts = blocks[n]["timestamp"]
            while head < n - 1:  # blocks without transactions in the rehearsal (clock warps, waits)
                rpc.call("evm_setNextBlockTimestamp", [hex(ts)], "ts")
                rpc.call("evm_mine", [], "mine")
                head += 1
            for tx in by_block[n]:
                cur = int(rpc.call("eth_getTransactionCount", [tx["from"], "pending"], "nonce"), 16)
                if cur < tx["nonce"]:
                    rpc.call("anvil_setNonce", [tx["from"], hex(tx["nonce"])], "setNonce")
                call = {"from": tx["from"], "nonce": hex(tx["nonce"]), "gas": hex(tx["gas"]), "value": tx["value"],
                        "data": tx["input"], "gasPrice": "0x0"}
                if tx["to"]:
                    call["to"] = tx["to"]
                hashes[tx["index"]] = rpc.call("eth_sendTransaction", [call], "send")
            if len(by_block[n]) != 1:
                sys.exit(f"block {n} holds {len(by_block[n])} transactions; the pre-state needs one per block")
            if wanted(by_block[n][0]):
                dump = rpc.call("anvil_dumpState", [], "dump")
                states[by_block[n][0]["index"]] = json.loads(zlib.decompress(bytes.fromhex(dump[2:]), 47))["accounts"]
            rpc.call("evm_setNextBlockTimestamp", [hex(ts)], "ts")
            rpc.call("evm_mine", [], "mine")
            head += 1
            for tx in by_block[n]:
                rc = rpc.call("eth_getTransactionReceipt", [hashes[tx["index"]]], "rc")
                got = (int(rc["blockNumber"], 16), int(rc["status"], 16), int(rc["gasUsed"], 16))
                want = (n, tx["anvilStatus"], tx["anvilGasUsed"])
                if got != want:
                    sys.exit(f"tx {tx['index']} ({tx.get('label')}): rebuilt (block, status, gasUsed) {got} "
                             f"differs from the rehearsal's {want}")
        print(f"rebuilt {len(hashes)} transactions in {head} blocks; every block, status and gasUsed matches",
              flush=True)
        flows = []
        for tx in bundle["transactions"]:
            if not wanted(tx):
                continue
            flows.append({"index": tx["index"], "label": tx.get("label"), "step": tx.get("step"),
                          "name": tx.get("label") or f"{tx.get('step')} transaction {tx['index']}", "block": tx["block"],
                          "timestamp": blocks[tx["block"]]["timestamp"],
                          "tx": {k: tx[k] for k in ("from", "to", "nonce", "gas", "value", "input", "anvilGasUsed",
                                                     "created")},
                          "prestate": states[tx["index"]]})
        with gzip.open(os.path.join(a.out, "prestate.json.gz"), "wt") as f:
            json.dump({"chainId": bundle["chainId"], "anvil": ANVIL_VERSION, "flows": flows}, f)
        print(f"saved the state before each of {len(flows)} transactions (labelled flows and the deploy) -> {a.out}/prestate.json.gz")
    finally:
        proc.terminate()
        proc.wait(timeout=20)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
