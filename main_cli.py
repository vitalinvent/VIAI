#!/usr/bin/env python3
"""Dedicated interactive terminal launcher for VIAI on Windows and Linux."""
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from vitalbench.app import console_main
    raise SystemExit(console_main())
