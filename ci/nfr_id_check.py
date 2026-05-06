"""Verify that NFR ids referenced from solution-arch markdown exist in the catalog."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)
_NFR_ID = re.compile(r"^NFR-[A-Z]{3,8}-[0-9]{3}$")


@dataclass
class IdCheckReport:
    found: set[str] = field(default_factory=set)
    unresolved: set[str] = field(default_factory=set)


def _catalog_ids(catalog_root: Path) -> set[str]:
    out: set[str] = set()
    for path in catalog_root.rglob("NFR-*.md"):
        text = path.read_text(encoding="utf-8")
        m = _FRONT_MATTER.match(text)
        if not m:
            continue
        fm = yaml.safe_load(m.group("fm")) or {}
        rid = fm.get("id")
        if isinstance(rid, str) and _NFR_ID.match(rid):
            out.add(rid)
    return out


def _referenced_ids(solutions_root: Path) -> set[str]:
    out: set[str] = set()
    for path in solutions_root.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        m = _FRONT_MATTER.match(text)
        if not m:
            continue
        fm = yaml.safe_load(m.group("fm")) or {}
        for rid in fm.get("nfrs", []) or []:
            if isinstance(rid, str):
                out.add(rid)
    return out


def scan(*, catalog_root: Path, solutions_root: Path) -> IdCheckReport:
    catalog = _catalog_ids(catalog_root)
    refs = _referenced_ids(solutions_root)
    return IdCheckReport(
        found=refs & catalog,
        unresolved=refs - catalog,
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="nfr-id-check")
    parser.add_argument("--catalog", type=Path, default=Path.cwd())
    parser.add_argument("--solutions", type=Path, required=True)
    args = parser.parse_args(argv)
    report = scan(catalog_root=args.catalog, solutions_root=args.solutions)
    if report.unresolved:
        for rid in sorted(report.unresolved):
            print(f"unresolved: {rid}", file=sys.stderr)
        return 1
    print(f"ok: {len(report.found)} ids resolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
