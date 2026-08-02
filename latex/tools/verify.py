#!/usr/bin/env python3
"""Verify the invariants of a composed JSPS application PDF."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from compose import CompositionError, verify_output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--template", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--hash-file", required=True, type=Path)
    args = parser.parse_args()
    try:
        messages = verify_output(args.template, args.output, args.hash_file)
    except (CompositionError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"Verified {args.output}")
    for message in messages:
        print(f"  OK  {message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
