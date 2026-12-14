#!/usr/bin/env python3
"""Exports every transaction of a live local rehearsal chain into a replay bundle.

Called by the patched rehearse-local.sh (EVC_EXPORT) while its anvil still runs, before the chain is stopped:
  export_bundle.py <anvil rpc> <rehearsal work dir> [bundle dir]
Writes <bundle dir>/bundle.json: chain id, every block that carries a transaction (number, timestamp), every
transaction (from, to, nonce, gas, value, input, anvil gasUsed and status, contract address), every address a
transaction created (top-level and internal CREATE/CREATE2, from callTracer), the code anvil holds at each address it
set by hardhat_setCode (the canonical Safe v1.4.1 stack), and labels: the step and flow each transaction belongs to,
read from the rehearsal's own records (flows.json, client-path-*.json).
"""
from __future__ import annotations

import glob
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

SAFE_STACK = [
    "0x4e1DCf7AD4e460CfD30791CCC4F9c8a4f820ec67",
    "0x29fcB43b46531BcA003ddC8FCB67FFE91900C762",
    "0xfd0732Dc9E303f09fCEf3a7388Ad10A83459Ec99",
    "0x9641d764fc13c8B624c04430C7356C1C7C8102e2",
]


def creates(frame: dict, out: list[str]) -> None:
    if frame.get("type") in ("CREATE", "CREATE2") and frame.get("to"):
        out.append(frame["to"].lower())
    for c in frame.get("calls", []) or []:
        creates(c, out)


def labels(work: str) -> dict[str, str]:
    """tx hash -> flow label, from the rehearsal's flow and client-path records."""
    out: dict[str, str] = {}
    flows = os.path.join(work, "flows.json")
    if os.path.exists(flows):
        with open(flows) as f:
            d = json.load(f)
        for row in d.get("gas", d.get("flowGas", [])) if isinstance(d, dict) else d:
            if isinstance(row, dict) and row.get("txHash"):
                out[row["txHash"].lower()] = "flows: " + row["step"]
    for path in sorted(glob.glob(os.path.join(work, "client-path-*.json"))):
        run = os.path.basename(path)[len("client-path-"):-len(".json")]
        with open(path) as f:
            d = json.load(f)
        for s in d.get("steps", []):
            if s.get("txHash"):
                out[s["txHash"].lower()] = f"client-path-{run}: " + s["name"]
    return out


def main(rpc_url: str, work: str, bundle_dir: str) -> int:
    rpc = t.Rpc(rpc_url, None, None)
    chain_id = int(rpc.call("eth_chainId", [], "chainId"), 16)
    head = int(rpc.call("eth_blockNumber", [], "head"), 16)
    blocks, txs = [], []
    for n in range(1, head + 1):
        b = rpc.call("eth_getBlockByNumber", [hex(n), True], f"b{n}")
        if not b["transactions"]:
            continue
        blocks.append({"number": n, "timestamp": int(b["timestamp"], 16), "gasLimit": int(b["gasLimit"], 16)})
        for tx in b["transactions"]:
            rc = rpc.call("eth_getTransactionReceipt", [tx["hash"]], "r")
            trace = rpc.call("debug_traceTransaction", [tx["hash"], {"tracer": "callTracer"}], "tr")
            created: list[str] = []
            creates(trace, created)
            if rc.get("contractAddress"):
                created.append(rc["contractAddress"].lower())
            txs.append({
                "block": n, "hash": tx["hash"].lower(), "from": tx["from"].lower(), "to": tx.get("to"),
                "nonce": int(tx["nonce"], 16), "gas": int(tx["gas"], 16), "value": tx["value"], "input": tx["input"],
                "anvilGasUsed": int(rc["gasUsed"], 16), "anvilStatus": int(rc["status"], 16),
                "created": sorted(set(created)),
            })
    safe = {a.lower(): rpc.call("eth_getCode", [a, "latest"], "code") for a in SAFE_STACK}
    lab = labels(work)
    steps = json.loads(os.environ.get("EVC_STEPS") or "[]")
    for tx in txs:
        tx["step"] = next((s["name"] for s in steps if s["fromBlock"] <= tx["block"] <= s["toBlock"]), None)
        tx["label"] = lab.get(tx["hash"])
    os.makedirs(bundle_dir, exist_ok=True)
    bundle = {"chainId": chain_id, "blocks": blocks, "transactions": txs, "safeStackCode": safe,
              "labelled": sum(1 for x in txs if x["label"])}
    with open(os.path.join(bundle_dir, "bundle.json"), "w") as f:
        json.dump(bundle, f)
    print(f"bundle: chain {chain_id}, {len(blocks)} blocks, {len(txs)} transactions, {bundle['labelled']} labelled, "
          f"{sum(len(x['created']) for x in txs)} created addresses -> {bundle_dir}/bundle.json")
    return 0


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        sys.exit("usage: export_bundle.py <anvil rpc> <rehearsal work dir> [bundle dir (default <work>/../bundle)]")
    w = sys.argv[2]
    sys.exit(main(sys.argv[1], w, sys.argv[3] if len(sys.argv) == 4 else os.path.join(w, "..", "bundle")))
