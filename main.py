#!/usr/bin/env python3
"""VIAI desktop benchmark launcher. GUI is default; -i enables CLI."""
from pathlib import Path
import multiprocessing
import sys

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    # Required by PyInstaller when multiprocessing is used on Windows.
    multiprocessing.freeze_support()

    from vitalbench.app import main

    raise SystemExit(main())
