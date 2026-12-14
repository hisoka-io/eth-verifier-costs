#!/usr/bin/env python3
"""Plants a wrong value in a saved JSON file (plain or .gz) for scripts/plant-check.sh; never used by a check.

Usage: plant_json.py <file> <path>=<json value> [<path>=<json value> ...]
A path is dot-separated keys and list indices (rows.131.gasUsed); a missing dict key is added; the value DELETE
removes the element.
"""
from __future__ import annotations

import gzip
import json
import sys


def main(argv: list[str]) -> int:
    path = argv[0]
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt") as f:
        doc = json.load(f)
    for edit in argv[1:]:
        where, value = edit.split("=", 1)
        keys = [int(k) if k.lstrip("-").isdigit() else k for k in where.split(".")]
        node = doc
        for k in keys[:-1]:
            node = node[k]
        if value == "DELETE":
            del node[keys[-1]]
        else:
            if isinstance(node, list) and keys[-1] not in range(-len(node), len(node)):
                raise SystemExit(f"{where}: no such element in {path}")
            node[keys[-1]] = json.loads(value)
    with opener(path, "wt") as f:
        json.dump(doc, f, indent=None if path.endswith(".gz") else 1)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
