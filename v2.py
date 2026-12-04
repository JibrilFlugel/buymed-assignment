"""v2 entry point: `python3 v2.py [input.json]` (stdin when no path is given)."""

import sys

from pricing_cli import run
from pricing_rules import VERSION_V2

if __name__ == "__main__":
    sys.exit(run(VERSION_V2, sys.argv))
