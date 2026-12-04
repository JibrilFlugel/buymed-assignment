"""Shared JSON in/out for both pricing versions.

Reads a JSON array from a file argument or stdin and prints the result array.
`v1.py` and `v2.py` are four-line entry points on top of this so the I/O rules
(exit codes, error messages, one array out) cannot drift between versions.
"""

import json
import sys

from pricing_rules import evaluate


def _read_input(argv):
    if len(argv) > 1:
        with open(argv[1], encoding="utf-8") as handle:
            return handle.read()
    return sys.stdin.read()


def run(version, argv):
    """Execute one version. Returns a process exit code."""
    try:
        text = _read_input(argv)
    except OSError as exc:
        print(f"cannot read input: {exc}", file=sys.stderr)
        return 2

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        print(f"input is not valid JSON: {exc}", file=sys.stderr)
        return 2

    if not isinstance(payload, list):
        print("input must be a JSON array of order objects", file=sys.stderr)
        return 2

    json.dump(evaluate(payload, version), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0
