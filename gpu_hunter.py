#!/usr/bin/env python3
"""Direct executable entrypoint for gpu-hunter (no install required)."""
from gpu_hunter.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
