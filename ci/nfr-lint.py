#!/usr/bin/env python3
"""ci/nfr-lint.py — usage: nfr-lint.py <NFR-*.md> [...]"""

from __future__ import annotations

import sys
from pathlib import Path

from ci.nfr_lint import lint_nfr


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: nfr-lint.py <NFR-*.md> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv:
        path = Path(arg)
        try:
            errs = lint_nfr(path)
        except Exception as exc:
            print(f"{path}: ERROR: {exc}", file=sys.stderr)
            rc = 1
            continue
        if errs:
            rc = 1
            for e in errs:
                print(f"{path}: {e.location}: {e.message}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
