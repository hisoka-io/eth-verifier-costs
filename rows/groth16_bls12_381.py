#!/usr/bin/env python3
"""Row: Howl's withdraw and deposit statements as Groth16 proofs on BLS12-381, verified through the EIP-2537 precompiles.

Runs rows/verify_alone.py on fixtures/groth16-bls12-381/: runtime bytecode and verify() calldata from Hisoka's
Groth16/BLS12-381 lab. Those keys come from a single-party circuit-specific setup that the lab's nbls draws from the
OS random source, so they are for measurement only (no ceremony).

Usage: groth16_bls12_381.py --rpc <url> [--rpc <url> ...] --out <dir> [--block <number>]
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from verify_alone import run  # noqa: E402

FIX = os.path.join(HERE, "..", "fixtures", "groth16-bls12-381")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rpc", action="append", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--block", type=int, help="simulate on top of this block (default: the latest)")
    a = ap.parse_args(argv)
    return run(FIX, "groth16-bls12-381", a.rpc, a.out, a.block)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
