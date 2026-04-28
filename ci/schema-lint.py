#!/usr/bin/env python3  # noqa: N999
"""CLI: schema-lint.py <path-to-md> [<path-to-md> ...]"""

from __future__ import annotations

import sys
from pathlib import Path

from ci.schema_lint import lint_doc


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: schema-lint.py <doc.md> [...]", file=sys.stderr)
        return 2
    rc = 0
    for arg in argv:
        path = Path(arg)
        try:
            errors = lint_doc(path)
        except Exception as exc:
            print(f"{path}: ERROR: {exc}", file=sys.stderr)
            rc = 1
            continue
        if errors:
            rc = 1
            for e in errors:
                print(f"{path}: {e.kind}: {e.location}: {e.message}", file=sys.stderr)
        else:
            print(f"{path}: OK")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
