"""v1 entry point: `python3 v1.py [input.json]` (stdin when no path is given)."""

import sys

from pricing_cli import run
from pricing_rules import VERSION_V1

if __name__ == "__main__":
    sys.exit(run(VERSION_V1, sys.argv))
