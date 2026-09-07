#!/usr/bin/env python3
"""
MeroShare IPO Automation Bot - Top Level Entry Point
"""

import sys
from pathlib import Path

# Ensure root directory and Bot package are in python path
root_dir = Path(__file__).resolve().parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from Bot.app.main import main

if __name__ == "__main__":
    main()
