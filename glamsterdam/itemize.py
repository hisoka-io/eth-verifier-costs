#!/usr/bin/env python3
"""Traces each Howl flow on a public endpoint from its saved pre-state and itemizes its gas.

For every transaction in a prestate.py output (labelled flows and the deploy), one read-only debug_traceCall with the callTracer runs the
transaction on the endpoint's rules: the whole state of the rebuilt rehearsal chain right before the transaction is
given as state overrides, and the block number and time are the rehearsal's own. From the call
tree it reads the total gasUsed, the client's own split into regular and EIP-8037 state gas where the client reports
it (go-ethereum on a Glamsterdam network: regularGasUsed, stateGasUsed), and the gas of every call into a proof
verifier (selector verify(bytes,bytes32[]) = 0xea50d0e4). With --replay it checks each total against the same
transaction's gasUsed in that network's full eth_simulateV1 replay, so the single-transaction trace is shown to be
the same execution.

Public endpoints may rotate between client backends, and not every client applies block overrides to debug_traceCall.
Each trace is therefore sent in one JSON-RPC batch with web3_clientVersion and a probe call that returns TIMESTAMP and
NUMBER under the same block overrides; a batch whose probe does not return the overridden values is retried (up to
--tries times) and never used. The client that served each trace is recorded.

Usage: itemize.py --rpc <url> --prestate <prestate.json.gz> --out <dir> [--replay <replay.json>] [--only <label text>]
                  [--block <number>]   (the block whose state backs any account the overrides leave out; default latest)
Writes <dir>/responses.json.gz, <dir>/itemized.json and <dir>/requests.json.gz. The saved requests carry, in place of
each state override (about 1.5 MB of JSON), the sha256 of its canonical JSON; prestate.py rebuilds the same state from
the committed bundle, and itemize.py --check-prestate confirms each hash before sending.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import time
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "txcost"))
import txcost as t  # noqa: E402

VERIFY_SELECTOR = "0xea50d0e4"
BALANCE = hex(10**24)
PROBE_ADDR = "0x00000000000000000000000000000000c0ffee04"
PROBE_CODE = "0x426000524360205260406000f3"  # TIMESTAMP, NUMBER -> 64-byte return


def traced(url: str, call: dict, cfg: dict, tries: int, at: str = "latest") -> tuple[dict, dict, str]:
    """One batch: client version, the trace, and a probe of the block overrides. Returns (request, response, client)."""
    bo = cfg["blockOverrides"]
    want = "0x" + int(bo["time"], 16).to_bytes(32, "big").hex() + int(bo["number"], 16).to_bytes(32, "big").hex()
    probe = {"from": call["from"], "to": PROBE_ADDR, "gas": "0x100000"}
    pcfg = {"tracer": "callTracer", "stateOverrides": {PROBE_ADDR: {"code": PROBE_CODE}}, "blockOverrides": bo}
    batch = [{"jsonrpc": "2.0", "id": 0, "method": "web3_clientVersion", "params": []},
             {"jsonrpc": "2.0", "id": 1, "method": "debug_traceCall", "params": [call, at, cfg]},
             {"jsonrpc": "2.0", "id": 2, "method": "debug_traceCall", "params": [probe, at, pcfg]}]
    last = ""
    for attempt in range(tries):
        body = t.post_json(url, batch, timeout=300, tries=3)
        if isinstance(body, list):
            by_id = {x.get("id"): x for x in body}
            client = (by_id.get(0) or {}).get("result") or "unknown"
            got = ((by_id.get(2) or {}).get("result") or {}).get("output")
            if got == want and 1 in by_id:
                return {"batch": batch}, by_id[1], client
            last = f"{client}: block overrides not applied (probe returned {got})"
        else:
            last = json.dumps(body)[:300]
        time.sleep(min(30, 2 + 4 * attempt))
    raise RuntimeError(f"no backend applied the block overrides in {tries} tries; last: {last}")


def quantity(v: int | str) -> int:
    """anvil dumps a nonce as a number, forge as a hex string."""
    return int(v, 16) if isinstance(v, str) else int(v)


SYSTEM_RANGE = 1 << 16  # precompiles (0x01-0x11, 0x100) and the zero address live below this


def overrides(prestate: dict, sender: str, created: list[str]) -> dict:
    """State overrides from an anvil state dump. Empty accounts below 0x10000 are left out: go-ethereum and ethrex treat a
    code override on a precompile address as replacing the precompile, and leaving these accounts out keeps MODEXP and
    ECRECOVER in place for the trace."""
    out = {}
    for addr, acct in prestate.items():
        if int(addr, 16) < SYSTEM_RANGE and acct.get("code", "0x") in ("0x", ""):
            continue
        o = {"balance": acct.get("balance", "0x0"), "nonce": hex(quantity(acct.get("nonce", 0))),
             "code": acct.get("code", "0x"), "state": acct.get("storage", {})}
        out[addr.lower()] = o
    out.setdefault(sender.lower(), {})["balance"] = BALANCE
    # An address this transaction creates may already hold code or a balance on the public network (the rehearsal
    # deploys from anvil's public development key, which many people also use there); it is emptied, as the replay does.
    for addr in created:
        out.setdefault(addr.lower(), {"code": "0x", "nonce": "0x0", "balance": "0x0", "state": {}})
    return out


def state_hash(state: dict) -> str:
    return hashlib.sha256(json.dumps(state, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def compact(req: dict) -> dict:
    out = json.loads(json.dumps(req))
    for item in out["batch"]:
        if item["method"] == "debug_traceCall" and len(item["params"][2]["stateOverrides"]) > 1:
            item["params"][2]["stateOverrides"] = {"sha256": state_hash(item["params"][2]["stateOverrides"])}
    return out


def verifier_frames(frame: dict, out: list[dict]) -> None:
    if (frame.get("input") or "").startswith(VERIFY_SELECTOR):
        out.append(frame)
    for c in frame.get("calls", []) or []:
        verifier_frames(c, out)


def num(frame: dict, key: str) -> int | None:
    v = frame.get(key)
    return int(v, 16) if v is not None else None


def regular(frame: dict) -> int | None:
    """Regular (non-state) gas: go-ethereum names it regularGasUsed, reth executionGasUsed."""
    return num(frame, "regularGasUsed") if "regularGasUsed" in frame else num(frame, "executionGasUsed")


def trace_fields(body: dict) -> dict:
    """The gas fields of one itemized row from its debug_traceCall response; check_itemized.py rebuilds rows with it."""
    if "error" in body:
        return {"gasUsed": None, "error": json.dumps(body["error"])[:300], "verifierCalls": []}
    top = body["result"]
    vf: list[dict] = []
    verifier_frames(top, vf)
    return {"gasUsed": num(top, "gasUsed"), "regularGasUsed": regular(top),
            "stateGasUsed": num(top, "stateGasUsed"), "error": top.get("error"), "verifierCalls": [
                {"to": v.get("to"), "type": v.get("type"), "gasUsed": num(v, "gasUsed"),
                 "regularGasUsed": regular(v), "stateGasUsed": num(v, "stateGasUsed"),
                 "inputBytes": (len(v.get("input", "0x")) - 2) // 2, "output": v.get("output"),
                 "error": v.get("error")} for v in vf]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", required=True)
    ap.add_argument("--prestate", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--replay", help="replay.json of the same network's full eth_simulateV1 replay")
    ap.add_argument("--only", help="only transactions whose name contains this text")
    ap.add_argument("--gas", type=int, default=16_777_216, help="gas limit per call (default: EIP-7825 cap)")
    ap.add_argument("--block", type=int, help="trace on top of this block (default: the latest)")
    ap.add_argument("--check-prestate", help="itemized.json of an earlier run: refuse if any state hash differs")
    ap.add_argument("--calls-only", action="store_true",
                    help="skip contract creations (some endpoints refuse a debug_traceCall without 'to')")
    ap.add_argument("--accept-clients", type=lambda v: [x.strip().lower() for x in v.split(",") if x.strip()],
                    default=[], help="comma-separated client names to accept (default: any); others are traced again")
    ap.add_argument("--attempts", type=int, default=6, help="traces per flow until one is accepted")
    ap.add_argument("--tries", type=int, default=12, help="batches to try per flow until the overrides apply")
    a = ap.parse_args(argv)
    with gzip.open(a.prestate, "rt") as f:
        pre = json.load(f)
    os.makedirs(a.out, exist_ok=True)
    rpc = t.Rpc(a.rpc, None, None)
    chain_id = int(rpc.call("eth_chainId", [], "chainId"), 16)
    if chain_id != pre["chainId"]:
        sys.exit(f"pre-state is for chain {pre['chainId']}, endpoint is chain {chain_id}")
    replay_rows = None
    if a.replay:
        with open(a.replay) as f:
            replay_rows = json.load(f)["rows"]
    flows = [x for x in pre["flows"] if (not a.only or a.only in x["name"]) and (x["tx"]["to"] or not a.calls_only)]
    expected = {}
    if a.check_prestate:
        with open(a.check_prestate) as f:
            expected = {r["index"]: r["stateSha256"] for r in json.load(f)["rows"]}
    requests, responses, rows = [], [], []
    for fl in flows:
        tx = fl["tx"]
        call = {"from": tx["from"], "gas": hex(a.gas), "value": tx["value"], "input": tx["input"]}
        if tx["to"]:
            call["to"] = tx["to"]
        cfg = {"tracer": "callTracer", "stateOverrides": overrides(fl["prestate"], tx["from"], tx.get("created", [])),
               "blockOverrides": {"number": hex(fl["block"]), "time": hex(fl["timestamp"])}}
        sh = state_hash(cfg["stateOverrides"])
        if fl["index"] in expected and expected[fl["index"]] != sh:
            sys.exit(f"{fl['name']}: rebuilt state hash {sh} differs from the saved {expected[fl['index']]}")
        earlier: list[dict] = []
        for attempt in range(a.attempts):
            req, body, client = traced(a.rpc, call, cfg, a.tries, hex(a.block) if a.block is not None else "latest")
            row = {"index": fl["index"], "name": fl["name"], "label": fl["label"], "step": fl["step"],
                   "stateSha256": sh, "client": client}
            row.update(trace_fields(body))
            if replay_rows is not None:
                r = replay_rows[fl["index"]]
                if (r.get("label"), r.get("step")) != (fl["label"], fl["step"]):
                    sys.exit(f"replay row {fl['index']} is {r.get('label')!r}, expected {fl['name']!r}")
                row["replayGasUsed"] = r["gasUsed"]
                row["matchesReplay"] = r["gasUsed"] == row["gasUsed"]
            # A load-balanced endpoint can hand a batch to a faulty backend (seen: "invalid opcode: SHL"). A trace that
            # differs from the replay, ends in an error, or comes from a client outside --accept-clients is traced
            # again; every earlier attempt stays in the record.
            accepted = (row.get("matchesReplay", True) and not row.get("error")
                        and (not a.accept_clients or client.split("/")[0].lower() in a.accept_clients))
            if accepted or attempt == a.attempts - 1:
                break
            earlier.append({k: row.get(k) for k in ("client", "gasUsed", "stateGasUsed", "error")})
            time.sleep(30)
        row["earlierAttempts"] = earlier
        requests.append(compact(req))
        responses.append(body)
        rows.append(row)
        vg = ", ".join(str(v["gasUsed"]) for v in row["verifierCalls"]) or "-"
        print(f"{fl['name']} [{client.split('/')[0]}]: gasUsed {row['gasUsed']} (regular {row['regularGasUsed']}, state "
              f"{row['stateGasUsed']}); verifier {vg}; replay match {row.get('matchesReplay')}", flush=True)
    with gzip.open(os.path.join(a.out, "requests.json.gz"), "wt") as f:
        json.dump(requests, f)
    with gzip.open(os.path.join(a.out, "responses.json.gz"), "wt") as f:
        json.dump(responses, f)
    summary = {"chainId": chain_id, "network": t.FORKS[chain_id]["name"], "rpc": a.rpc, "gasPerCall": a.gas,
               "flows": len(rows), "errors": sum(1 for r in rows if r.get("error")),
               "replayMatches": sum(1 for r in rows if r.get("matchesReplay")), "rows": rows}
    with open(os.path.join(a.out, "itemized.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(f"{summary['network']}: {len(rows)} flows traced, {summary['errors']} with an error, "
          f"{summary['replayMatches']} of {len(rows)} totals equal the full replay")
    return 0 if summary["errors"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
