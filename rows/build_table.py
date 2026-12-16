#!/usr/bin/env python3
"""Builds the verifier-cost table (rows/TABLE.md, rows/table.json) from saved, re-runnable inputs.

Row kinds:
  MEASURED here  Howl UltraHonk flows (glamsterdam/results, eth_simulateV1), Howl UltraHonk and Groth16/BLS12-381
                 verifiers called alone (rows/results, eth_simulateV1), Howl staged WHIR verify flows
                 (rows/results, eth_simulateV1), Tacit landed blocks (rows/saved/tacit-starfish, txcost from saved
                 receipts grouped by the contracts' own events), mainnet transactions (rows/saved, txcost from
                 saved receipts; a row may cover several transactions, shown as a range)
  READ           a project's own published figure (rows/sources.json), with a DERIVED Glamsterdam projection when the
                 published numbers fix the calldata composition (execution held constant; EIP-8037/8038 not included)
Hoodi column: the same MEASURED rows on Hoodi under its live Glamsterdam rules (the per-flow table of the live Hoodi
replay, and verifier runs saved with a -hoodi suffix); every Hoodi run must report Glamsterdam rules.
Usage: build_table.py [--glam-table <glamsterdam/results/<run>-full-table>] [--groth16 <rows/results/<run>-groth16-bls12-381>]
                      [--ultrahonk <rows/results/<run>-howl-ultrahonk>] [--whir <rows/results/<run>-howl-whir-staged>]
                      [--hoodi-table <glamsterdam/results/<run>-hoodi-live-table>] [--groth16-hoodi <dir>]
                      [--ultrahonk-hoodi <dir>] [--whir-hoodi <dir>]
Defaults: the newest run of each.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "txcost"))
import txcost as t  # noqa: E402

sys.path.insert(0, HERE)
from find_withdrawals import latest_hashes  # noqa: E402


def newest(pattern: str) -> str:
    found = sorted(glob.glob(os.path.join(ROOT, pattern)))
    if not found:
        raise SystemExit(f"nothing matches {pattern}")
    return found[-1]


def fmt(v) -> str:
    return f"{v:,}" if isinstance(v, int) else (v if v is not None else "-")


def span(values: list[int]) -> int | str:
    """One value, or 'min to max' over several transactions."""
    lo, hi = min(values), max(values)
    return lo if lo == hi else f"{lo:,} to {hi:,}"


def project_read(r: dict) -> dict | None:
    """Glamsterdam projection for a READ row whose figures fix the zero/non-zero split (DERIVED)."""
    n = r.get("calldataBytes")
    used, ex = r.get("gasUsed"), r.get("execution")
    if not isinstance(n, int) or not isinstance(used, int) or not isinstance(ex, int):
        return None
    cd_gas = r.get("calldataGas", used - 21_000 - ex)
    nonzero = (cd_gas - 4 * n) // 12
    zero = n - nonzero
    if 4 * zero + 16 * nonzero != cd_gas:
        return None
    s = t.TxShape(zero, nonzero, False, False, False, 0, 0, 0)
    sp = t.split("prague", s, 21_000 + cd_gas + ex)
    p = t.project(sp, s, "glamsterdam")
    return {"zeroBytes": zero, "pragueFloor": sp.floor, "pragueFloorBinds": sp.floor_binds,
            "glamFloor": p.floor, "glamGasUsed": p.gas_used_min, "glamFloorBinds": p.floor_binds}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--glam-table")
    ap.add_argument("--groth16")
    ap.add_argument("--ultrahonk")
    ap.add_argument("--whir")
    ap.add_argument("--hoodi-table")
    ap.add_argument("--groth16-hoodi")
    ap.add_argument("--ultrahonk-hoodi")
    ap.add_argument("--whir-hoodi")
    a = ap.parse_args(argv)
    glam_dir = a.glam_table or newest("glamsterdam/results/*-full-table")
    g16_dir = a.groth16 or newest("rows/results/*-groth16-bls12-381")
    uh_dir = a.ultrahonk or newest("rows/results/*-howl-ultrahonk")
    whir_dir = a.whir or newest("rows/results/*-howl-whir-staged")
    hoodi = {"table": a.hoodi_table or newest("glamsterdam/results/*-hoodi-live-table"),
             "groth16": a.groth16_hoodi or newest("rows/results/*-groth16-bls12-381-hoodi"),
             "ultrahonk": a.ultrahonk_hoodi or newest("rows/results/*-howl-ultrahonk-hoodi"),
             "whir": a.whir_hoodi or newest("rows/results/*-howl-whir-staged-hoodi")}
    hoodi_rows = {}
    for k in ("groth16", "ultrahonk", "whir"):
        with open(os.path.join(hoodi[k], "row.json")) as f:
            hoodi_rows[k] = {x.get("statement") or x.get("circuit"): x for x in json.load(f)["rows"]
                             if x["network"] == "hoodi"}
        if not hoodi_rows[k] or any(x["rule"] != "glamsterdam" for x in hoodi_rows[k].values()):
            raise SystemExit(f"{hoodi[k]}: no Hoodi rows, or a row not under Glamsterdam rules")
    with open(os.path.join(hoodi["table"], "per-flow.json")) as f:
        hoodi_pf = json.load(f)
    if [g["rule"] for g in hoodi_pf["glam"] if g["network"] == "hoodi"] != ["glamsterdam"]:
        raise SystemExit(f"{hoodi['table']}: no Hoodi column under Glamsterdam rules")
    hoodi_flows = {x["flow"]: x["hoodi"] for x in hoodi_pf["rows"]}
    with open(os.path.join(HERE, "sources.json")) as f:
        src = json.load(f)
    rows = []

    with open(os.path.join(glam_dir, "per-flow.json")) as f:
        pf = json.load(f)
    for flow, rid in (("warm pool, client: withdraw", "howl-ultrahonk-withdraw"),
                      ("warm pool, client: transfer", "howl-ultrahonk-transfer")):
        r = next(x for x in pf["rows"] if x["flow"] == flow)
        flow_key, flow = flow, flow.split(": ")[1]
        rows.append({
            "id": rid, "project": "Howl (hisoka-io/darkpool at b17ae056)", "tag": "MEASURED",
            "system": "UltraHonk ZK over BN254 (bb 5.3.0, optimized verifier)",
            "scope": f"one {flow} transaction on a warm pool, whole transaction including pool logic",
            "calldataBytes": r["calldataBytes"], "osaka": r["mainnet"], "glamsterdam": r["sepolia"],
            "glamsterdamHoodi": hoodi_flows[flow_key], "hoodiSource": os.path.relpath(hoodi["table"], ROOT),
            "source": os.path.relpath(glam_dir, ROOT),
            "reproduce": "glamsterdam/replay.py (README, Glamsterdam per-flow)"})

    with open(os.path.join(uh_dir, "row.json")) as f:
        uh = json.load(f)
    for stmt in ("withdraw", "transfer"):
        by = {x["network"]: x for x in uh["rows"] if x["statement"] == stmt}
        rows.append({
            "id": f"howl-ultrahonk-{stmt}-verify", "project": "Howl (hisoka-io/darkpool at b17ae056)", "tag": "MEASURED",
            "system": "UltraHonk ZK over BN254 (bb 5.3.0, optimized verifier)",
            "scope": f"verify() of one {stmt} proof, called directly (verifier only, "
                     f"{by['mainnet']['verifyExecution']:,} execution)",
            "calldataBytes": by["mainnet"]["calldataBytes"], "osaka": by["mainnet"]["gasUsed"],
            "glamsterdam": by["sepolia"]["gasUsed"], "glamsterdamHoodi": hoodi_rows["ultrahonk"][stmt]["gasUsed"],
            "hoodiSource": os.path.relpath(hoodi["ultrahonk"], ROOT), "source": os.path.relpath(uh_dir, ROOT), "reproduce": "rows/verify_alone.py --fixtures fixtures/howl-ultrahonk"})

    with open(os.path.join(g16_dir, "row.json")) as f:
        g16 = json.load(f)
    for stmt in ("withdraw", "deposit"):
        by = {x["network"]: x for x in g16["rows"] if x["statement"] == stmt}
        rows.append({
            "id": f"groth16-bls12-381-{stmt}", "project": "Howl statement ported to Groth16 (Hisoka Groth16 lab)",
            "tag": "MEASURED", "system": "Groth16 over BLS12-381 via EIP-2537 (single-party setup from OS randomness: measurement only)",
            "scope": f"verify() of one {stmt} proof, called directly (verifier only, {by['mainnet']['verifyExecution']:,} execution)",
            "calldataBytes": by["mainnet"]["calldataBytes"], "osaka": by["mainnet"]["gasUsed"],
            "glamsterdam": by["sepolia"]["gasUsed"], "glamsterdamHoodi": hoodi_rows["groth16"][stmt]["gasUsed"],
            "hoodiSource": os.path.relpath(hoodi["groth16"], ROOT), "source": os.path.relpath(g16_dir, ROOT), "reproduce": "rows/groth16_bls12_381.py"})

    with open(os.path.join(whir_dir, "row.json")) as f:
        wh = json.load(f)
    for circuit in ("transfer", "withdraw"):
        by = {x["network"]: x for x in wh["rows"] if x["circuit"] == circuit}
        m = by["mainnet"]
        rows.append({
            "id": f"howl-whir-staged-{circuit}", "project": "Howl statement as Spartan + WHIR (Hisoka WHIR lab)",
            "tag": "MEASURED", "system": "Spartan + WHIR over the BN254 scalar field (ProveKit, Keccak transcript), "
                                         "staged verify-and-record, no recursion",
            "scope": f"verify of one {circuit} proof: the proof transaction, {m['verifyTransactions'] - 2} stage "
                     f"transactions and a final verify() call that reads the record (verifier only; one-time creates and the "
                     f"matrix data contracts excluded)",
            "transactions": m["verifyTransactions"], "calldataBytes": m["proofCalldataBytes"],
            "osaka": m["verifyGas"], "glamsterdam": by["sepolia"]["verifyGas"],
            "glamsterdamHoodi": hoodi_rows["whir"][circuit]["verifyGas"],
            "hoodiSource": os.path.relpath(hoodi["whir"], ROOT), "source": os.path.relpath(whir_dir, ROOT),
            "reproduce": "rows/whir_staged.py --fixtures fixtures/howl-whir-staged"})

    with open(os.path.join(HERE, "saved", "tacit-starfish", "row.json")) as f:
        tb = json.load(f)["blocks"]
    rows.append({
        "id": "tacit-starfish-mainnet", "project": "Tacit STARFISH (TacitBlocksV2 on mainnet)", "tag": "MEASURED",
        "system": "Ziren hash-based STARK leg (terminal verifier) plus SP1 leg",
        "scope": f"per landed block of spends: begin and two step transactions on the terminal verifier, then land "
                 f"(whole transactions including pool logic); the {len(tb)} latest landings in blocks "
                 f"{tb[0]['landBlock']:,} to {tb[-1]['landBlock']:,}",
        "transactions": sum(b["transactions"] for b in tb),
        "calldataBytes": span([b["calldataBytes"] for b in tb]), "osaka": span([b["gasUsed"] for b in tb]),
        "glamsterdam": span([b["glamsterdamProjected"] for b in tb]), "glamsterdamTag": "DERIVED (execution held)",
        "glamsterdamHoodi": None, "source": "rows/saved/tacit-starfish",
        "reproduce": "rows/tacit_blocks.py --rpc <mainnet url> --trace-rpc <url> --to <block>"})

    for r in src["tx"]:
        hashes = r.get("hashes") or [r["hash"]]
        scope = r["scope"]
        logs_req = os.path.join(HERE, "saved", r["id"], "logs.request.json")
        if os.path.exists(logs_req):
            # Rows picked by find_withdrawals.py: the selection and the block range come from the saved eth_getLogs.
            with open(logs_req) as f:
                q = json.load(f)["params"][0]
            with open(os.path.join(HERE, "saved", r["id"], "logs.response.json")) as f:
                picked = latest_hashes(json.load(f)["result"], len(hashes))
            if [h.lower() for h in picked] != [h.lower() for h in hashes]:
                raise SystemExit(f"{r['id']}: sources.json hashes are not the {len(hashes)} latest in the saved log")
            scope = scope.format(count=len(hashes), fromBlock=f"{int(q['fromBlock'], 16):,}",
                                 toBlock=f"{int(q['toBlock'], 16):,}")
        outs = [t.analyse(t.Rpc(None, None, os.path.join(HERE, "saved", r["id"])), h, "glamsterdam") for h in hashes]
        rows.append({
            "id": r["id"], "project": r["project"], "tag": "MEASURED", "system": r["system"], "scope": scope,
            "transactions": len(outs), "calldataBytes": span([o["calldataBytes"] for o in outs]),
            "osaka": span([o["observed"]["gas_used"] for o in outs]),
            "execution": span([o["observed"]["execution"] for o in outs]),
            "floorBinds": sum(1 for o in outs if o["observed"]["floor_binds"]),
            "glamsterdam": span([o["projected"]["gas_used_min"] for o in outs]),
            "glamsterdamTag": "DERIVED (execution held)", "glamsterdamHoodi": None, "source": r["source"],
            "reproduce": f"txcost/txcost.py --rpc <mainnet url> {' '.join(hashes)}"})

    for r in src["read"]:
        p = project_read(r)
        rows.append({
            "id": r["id"], "project": r["project"], "tag": "READ", "system": r["system"], "scope": r["scope"],
            "calldataBytes": r["calldataBytes"], "osaka": r["gasUsed"],
            "glamsterdam": p["glamGasUsed"] if p else None, "glamsterdamTag": "DERIVED (execution held)" if p else None,
            "glamsterdamHoodi": None, "projection": p, "source": r["source"], "reproduce": "rows/build_table.py"})

    with open(os.path.join(HERE, "table.json"), "w") as f:
        json.dump({"glamTable": os.path.relpath(glam_dir, ROOT), "groth16": os.path.relpath(g16_dir, ROOT),
                   "ultrahonk": os.path.relpath(uh_dir, ROOT), "whir": os.path.relpath(whir_dir, ROOT),
                   "hoodi": {k: os.path.relpath(v, ROOT) for k, v in hoodi.items()}, "rows": rows}, f, indent=1)
    lines = ["| Row | Project | Proof system | Scope | Tag | Calldata B | Gas, Osaka rules | Gas, Glamsterdam rules | "
             "Gas, Glamsterdam rules on Hoodi |",
             "|---|---|---|---|---|---:|---:|---:|---:|"]
    for r in rows:
        glam = fmt(r["glamsterdam"])
        if r["glamsterdam"] is not None and r.get("glamsterdamTag"):
            glam += " (DERIVED)"
        lines.append(f"| {r['id']} | {r['project']} | {r['system']} | {r['scope']} | {r['tag']} | "
                     f"{fmt(r['calldataBytes'])} | {fmt(r['osaka'])} | {glam} | {fmt(r['glamsterdamHoodi'])} |")
    with open(os.path.join(HERE, "TABLE.md"), "w") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
