#!/usr/bin/env python3
"""txcost: gasUsed, calldata bytes and the calldata-floor versus execution split of Ethereum transactions.

For each transaction hash it reads the transaction and its receipt from a JSON-RPC endpoint, picks the gas rules active
at the transaction's block (from the network's fork timestamps), recomputes intrinsic gas and the calldata floor,
checks that the receipt's gasUsed is consistent with them, and splits gasUsed into intrinsic, execution and the floor
surcharge. It then projects the same transaction onto another rule set (default: Glamsterdam) with execution held
constant, which isolates the calldata and base-cost changes (EIP-2780, EIP-7976, EIP-7981). Execution repricing
(EIP-8037 state gas, EIP-8038 state access) needs a simulation; see glamsterdam/ in this repository.

Rule sets (EIP texts pinned in SOURCES.md):
  istanbul     EIP-2028 calldata pricing, no floor
  prague       EIP-7623 floor: 21000 + 10 * tokens (from Pectra; Fusaka/Osaka keeps it)
  glamsterdam  EIP-2780 decomposed base, EIP-7976 floor of 64 gas per byte, EIP-7981 access-list data surcharge

Usage:
  txcost.py --rpc <url> [--network mainnet|sepolia|hoodi] [--save <dir>] [--project glamsterdam] <hash>...
  txcost.py --replay <dir> [--project glamsterdam] <hash>...    (offline, from saved responses)
Output: one JSON object per transaction on stdout.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from dataclasses import dataclass, asdict

# Fork activation timestamps, READ from ethereum/EIPs at 3af21509 (EIP-7600 Pectra, EIP-7773 Glamsterdam).
FORKS = {
    1: {"name": "mainnet", "prague": 1746612311, "glamsterdam": None},
    11155111: {"name": "sepolia", "prague": 1741159776, "glamsterdam": 1791294816},
    560048: {"name": "hoodi", "prague": 1742999832, "glamsterdam": 1797361944},
}
RULES = ("istanbul", "prague", "glamsterdam")

TX_BASE_LEGACY = 21_000
CREATE_LEGACY = 32_000
INITCODE_WORD_COST = 2
STANDARD_TOKEN_COST = 4
FLOOR_PER_TOKEN_7623 = 10
FLOOR_PER_BYTE_7976 = 64
ACCESS_LIST_ADDRESS_COST = 2_400
ACCESS_LIST_STORAGE_KEY_COST = 1_900
ACCESS_LIST_DATA_PER_BYTE_7981 = 64
AUTH_COST_PRAGUE = 25_000
# EIP-2780 primitives
TX_BASE_COST = 12_000
TX_VALUE_COST = 6_000
COLD_ACCOUNT_ACCESS = 3_000
CREATE_ACCESS = 12_000
EXECUTION_PER_AUTH_BASE_COST = 7_816


@dataclass(frozen=True)
class TxShape:
    """The state-independent facts of a transaction that intrinsic gas and the floor depend on."""

    zero_bytes: int
    nonzero_bytes: int
    is_create: bool
    is_self_transfer: bool
    has_value: bool
    access_list_addresses: int
    access_list_keys: int
    authorizations: int

    @property
    def calldata_bytes(self) -> int:
        return self.zero_bytes + self.nonzero_bytes

    @property
    def tokens(self) -> int:
        return self.zero_bytes + 4 * self.nonzero_bytes

    @property
    def initcode_words(self) -> int:
        return (self.calldata_bytes + 31) // 32 if self.is_create else 0


def shape_of(tx: dict) -> TxShape:
    data = bytes.fromhex(tx["input"][2:])
    zero = data.count(0)
    to = tx.get("to")
    access_list = tx.get("accessList") or []
    return TxShape(
        zero_bytes=zero,
        nonzero_bytes=len(data) - zero,
        is_create=to is None,
        is_self_transfer=to is not None and to.lower() == tx["from"].lower(),
        has_value=int(tx.get("value", "0x0"), 16) > 0,
        access_list_addresses=len(access_list),
        access_list_keys=sum(len(e.get("storageKeys", [])) for e in access_list),
        authorizations=len(tx.get("authorizationList") or []),
    )


def base_cost(rule: str, s: TxShape) -> int:
    """The per-transaction base the floor sits on (21000 before Glamsterdam; EIP-2780 decomposition after)."""
    if rule != "glamsterdam":
        return TX_BASE_LEGACY
    base = TX_BASE_COST
    if s.is_create:
        base += CREATE_ACCESS
    elif not s.is_self_transfer:
        base += COLD_ACCOUNT_ACCESS
        if s.has_value:
            base += TX_VALUE_COST
    return base


def intrinsic_gas(rule: str, s: TxShape) -> int:
    """Intrinsic gas charged before execution (execution gas only; EIP-8037 state gas is charged at runtime)."""
    gas = base_cost(rule, s) + STANDARD_TOKEN_COST * s.tokens
    gas += ACCESS_LIST_ADDRESS_COST * s.access_list_addresses + ACCESS_LIST_STORAGE_KEY_COST * s.access_list_keys
    if s.is_create:
        gas += INITCODE_WORD_COST * s.initcode_words
        if rule != "glamsterdam":
            gas += CREATE_LEGACY
    gas += s.authorizations * (EXECUTION_PER_AUTH_BASE_COST if rule == "glamsterdam" else AUTH_COST_PRAGUE)
    if rule == "glamsterdam":
        gas += access_list_data_cost(s)
    return gas


def access_list_data_cost(s: TxShape) -> int:
    return ACCESS_LIST_DATA_PER_BYTE_7981 * (20 * s.access_list_addresses + 32 * s.access_list_keys)


def floor_gas(rule: str, s: TxShape) -> int:
    """The calldata floor gasUsed can never go below (0 when the rule has none)."""
    if rule == "istanbul":
        return 0
    if rule == "prague":
        return TX_BASE_LEGACY + FLOOR_PER_TOKEN_7623 * s.tokens
    return base_cost(rule, s) + FLOOR_PER_BYTE_7976 * s.calldata_bytes + access_list_data_cost(s)


def rule_at(chain_id: int, timestamp: int) -> str:
    forks = FORKS.get(chain_id)
    if forks is None:
        raise ValueError(f"chain {chain_id} has no fork table entry; known chains: {sorted(FORKS)}")
    if forks["glamsterdam"] is not None and timestamp >= forks["glamsterdam"]:
        return "glamsterdam"
    if timestamp >= forks["prague"]:
        return "prague"
    return "istanbul"


class InconsistentReceipt(ValueError):
    """gasUsed is below what the chosen rule allows: wrong rule, wrong formula, or a non-standard chain."""


@dataclass(frozen=True)
class Split:
    rule: str
    gas_used: int
    intrinsic: int
    floor: int
    floor_binds: bool
    execution: int | None
    execution_max: int


def split(rule: str, s: TxShape, gas_used: int) -> Split:
    """Split a receipt's gasUsed under `rule`. When the floor binds, execution is only bounded above."""
    intrinsic = intrinsic_gas(rule, s)
    floor = floor_gas(rule, s)
    if gas_used < intrinsic or gas_used < floor:
        raise InconsistentReceipt(
            f"gasUsed {gas_used} is below intrinsic {intrinsic} or floor {floor} under rule {rule}"
        )
    binds = floor > intrinsic and gas_used == floor
    if binds:
        return Split(rule, gas_used, intrinsic, floor, True, None, floor - intrinsic)
    execution = gas_used - intrinsic
    return Split(rule, gas_used, intrinsic, floor, False, execution, execution)


@dataclass(frozen=True)
class Projection:
    rule: str
    intrinsic: int
    floor: int
    gas_used_min: int
    gas_used_max: int
    floor_binds: bool | None


def project(sp: Split, s: TxShape, rule: str) -> Projection:
    """gasUsed under `rule` with execution held at its value under the observed rule (range when it is bounded)."""
    intrinsic = intrinsic_gas(rule, s)
    floor = floor_gas(rule, s)
    lo_exec = sp.execution if sp.execution is not None else 0
    lo = max(intrinsic + lo_exec, floor)
    hi = max(intrinsic + sp.execution_max, floor)
    if hi == floor:
        binds: bool | None = True
    elif lo > floor:
        binds = False
    else:
        binds = None
    return Projection(rule, intrinsic, floor, lo, hi, binds)


RETRY_STATUS = (408, 429, 500, 502, 503, 504)


def post_json(url: str, request: dict | list, timeout: int = 120, tries: int = 4) -> dict | list:
    """POST one JSON-RPC request or batch; retries rate-limit and gateway errors with backoff (2, 4, 8 s)."""
    import time
    import urllib.error
    data = json.dumps(request).encode()
    for attempt in range(tries):
        req = urllib.request.Request(url, data=data,
                                     headers={"content-type": "application/json", "user-agent": "txcost/1"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            detail = e.read()[:300].decode(errors="replace")
            if e.code not in RETRY_STATUS or attempt == tries - 1:
                method = request["method"] if isinstance(request, dict) else "batch"
                raise RuntimeError(f"{method} -> HTTP {e.code} from {url}: {detail}") from e
        time.sleep(2 ** (attempt + 1))
    raise RuntimeError("unreachable")


class Rpc:
    """Minimal JSON-RPC client that saves every request and response, or replays them from a directory."""

    def __init__(self, url: str | None, save_dir: str | None, replay_dir: str | None):
        self.url, self.save_dir, self.replay_dir = url, save_dir, replay_dir
        if save_dir:
            os.makedirs(save_dir, exist_ok=True)

    def call(self, method: str, params: list, tag: str):
        request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        if self.replay_dir:
            with open(os.path.join(self.replay_dir, f"{tag}.response.json")) as f:
                body = json.load(f)
        else:
            body = post_json(self.url, request)
            if self.save_dir:
                with open(os.path.join(self.save_dir, f"{tag}.request.json"), "w") as f:
                    json.dump(request, f, indent=1)
                with open(os.path.join(self.save_dir, f"{tag}.response.json"), "w") as f:
                    json.dump(body, f, indent=1)
        if "error" in body:
            raise RuntimeError(f"{method} ({tag}): {json.dumps(body['error'])[:400]}")
        return body["result"]


def analyse(rpc: Rpc, tx_hash: str, project_to: str | None) -> dict:
    h = tx_hash.lower()
    tx = rpc.call("eth_getTransactionByHash", [h], f"{h}.tx")
    rc = rpc.call("eth_getTransactionReceipt", [h], f"{h}.receipt")
    if tx is None or rc is None:
        raise RuntimeError(f"{h}: transaction or receipt not found on this endpoint")
    chain_id = int(rpc.call("eth_chainId", [], "chainId"), 16)
    block = rpc.call("eth_getBlockByNumber", [rc["blockNumber"], False], f"block-{int(rc['blockNumber'], 16)}")
    ts = int(block["timestamp"], 16)
    rule = rule_at(chain_id, ts)
    s = shape_of(tx)
    sp = split(rule, s, int(rc["gasUsed"], 16))
    out = {
        "hash": h, "chainId": chain_id, "network": FORKS[chain_id]["name"], "block": int(rc["blockNumber"], 16),
        "timestamp": ts, "status": int(rc["status"], 16), "to": tx.get("to"), "selector": tx["input"][:10],
        "calldataBytes": s.calldata_bytes, "zeroBytes": s.zero_bytes, "nonzeroBytes": s.nonzero_bytes,
        "observed": asdict(sp),
    }
    if project_to and project_to != rule:
        out["projected"] = asdict(project(sp, s, project_to))
        out["projected"]["note"] = "execution held at the observed value; EIP-8037/8038 repricing not included"
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", help="JSON-RPC endpoint (public, keyless)")
    ap.add_argument("--save", help="directory to save every request and response")
    ap.add_argument("--replay", help="directory of saved responses (offline)")
    ap.add_argument("--project", default="glamsterdam", choices=RULES + ("none",))
    ap.add_argument("hashes", nargs="+")
    a = ap.parse_args(argv)
    if not a.rpc and not a.replay:
        ap.error("give --rpc <url> or --replay <dir>")
    rpc = Rpc(a.rpc, a.save, a.replay)
    rc = 0
    for h in a.hashes:
        try:
            print(json.dumps(analyse(rpc, h, None if a.project == "none" else a.project)))
        except (InconsistentReceipt, RuntimeError, ValueError, OSError) as e:
            print(json.dumps({"hash": h, "error": str(e)}))
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
