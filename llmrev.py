#!/usr/bin/env python3
"""Entry point: python3 llmrev.py scan ./my-app"""

import sys

from llmrev.cli import main

if __name__ == "__main__":
    sys.exit(main())
