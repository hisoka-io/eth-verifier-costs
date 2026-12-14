#!/usr/bin/env python3
"""Rebuild the Groth16/BLS12-381 row's inputs from their sources and compare them with the committed hex files.

fixtures/groth16-bls12-381/ holds, per statement (withdraw, deposit):
  src/<Name>Verifier.sol   the generated verifier (verifying key inlined)
  proofs/<stmt>.json       the proof and public inputs, EIP-2537 encoding
  <stmt>.calldata.hex      verify(bytes proof, bytes32[] publicInputs) calldata, rebuilt here from proofs/<stmt>.json
  <stmt>.runtime.hex       runtime bytecode, rebuilt here with solc 0.8.30 (optimizer on, 200 runs, EVM prague)

Without --solc only the calldata is rebuilt (standard library only, no network). With --solc the runtime bytecode is
rebuilt too. --write replaces the hex files instead of comparing. Exit 0 only when every rebuilt file is equal.

Usage: groth16_fixtures.py [--solc <path to solc 0.8.30>] [--write]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.normpath(os.path.join(HERE, "..", "fixtures", "groth16-bls12-381"))
STATEMENTS = {"withdraw": "WithdrawVerifier", "deposit": "DepositVerifier"}
VERIFY_SELECTOR = "ea50d0e4"  # verify(bytes,bytes32[])
SOLC_VERSION = "0.8.30"


def word(n: int) -> bytes:
    return n.to_bytes(32, "big")


def calldata(proof_file: str) -> str:
    with open(proof_file) as f:
        p = json.load(f)
    proof = bytes.fromhex(p["proof_a"] + p["proof_b"] + p["proof_c"])
    inputs = [int(x, 16) for x in p["public_inputs"]]
    head = word(64) + word(64 + 32 + len(proof))
    body = word(len(proof)) + proof + word(len(inputs)) + b"".join(word(x) for x in inputs)
    return "0x" + VERIFY_SELECTOR + (head + body).hex()


def runtime(solc: str, name: str) -> str:
    key = f"src/{name}.sol"
    with open(os.path.join(FIX, key)) as f:
        source = f.read()
    request = {"language": "Solidity", "sources": {key: {"content": source}},
               "settings": {"optimizer": {"enabled": True, "runs": 200}, "evmVersion": "prague",
                            "outputSelection": {"*": {"*": ["evm.deployedBytecode.object"]}}}}
    version = subprocess.run([solc, "--version"], capture_output=True, text=True, check=True).stdout
    if f"Version: {SOLC_VERSION}+" not in version:
        sys.exit(f"{solc} is not solc {SOLC_VERSION}: {version.strip().splitlines()[-1]}")
    out = json.loads(subprocess.run([solc, "--standard-json"], input=json.dumps(request),
                                    capture_output=True, text=True, check=True).stdout)
    errors = [e["formattedMessage"] for e in out.get("errors", []) if e.get("severity") == "error"]
    if errors:
        sys.exit(f"solc failed on {key}: {errors[0]}")
    return "0x" + out["contracts"][key][name]["evm"]["deployedBytecode"]["object"]


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--solc", help=f"path to solc {SOLC_VERSION}; rebuild the runtime bytecode too")
    ap.add_argument("--write", action="store_true", help="replace the hex files instead of comparing")
    a = ap.parse_args(argv)
    fails = 0
    for stmt, name in STATEMENTS.items():
        rebuilt = {f"{stmt}.calldata.hex": calldata(os.path.join(FIX, "proofs", f"{stmt}.json"))}
        if a.solc:
            rebuilt[f"{stmt}.runtime.hex"] = runtime(a.solc, name)
        for fname, value in rebuilt.items():
            path = os.path.join(FIX, fname)
            if a.write:
                with open(path, "w") as f:
                    f.write(value + "\n")
                print(f"{fname}: written ({(len(value) - 2) // 2} bytes)")
                continue
            with open(path) as f:
                committed = f.read().strip()
            ok = committed == value
            fails += not ok
            print(f"{fname}: rebuilt {(len(value) - 2) // 2} bytes, {'equal' if ok else 'MISMATCH'} to the committed file")
    print(f"groth16 fixtures: {fails} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
