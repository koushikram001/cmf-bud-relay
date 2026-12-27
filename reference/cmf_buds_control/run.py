"""Frozen-app entry point (used by PyInstaller; not part of the package)."""

import sys

from cmf_buds.__main__ import main

if __name__ == "__main__":
    main(sys.argv[1:])
