"""Validate a single NFR markdown file against schemas/nfr.json."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = REPO_ROOT / "schemas" / "nfr.json"

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class LintError:
    location: str
    message: str


def _load_front_matter(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(path)
    text = path.read_text(encoding="utf-8")
    m = _FRONT_MATTER.match(text)
    if not m:
        raise ValueError(f"{path}: missing YAML front-matter")
    return yaml.safe_load(m.group("fm")) or {}


def lint_nfr(path: Path) -> list[LintError]:
    fm = _load_front_matter(Path(path))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errs: list[LintError] = []
    for err in validator.iter_errors(fm):
        loc = "/" + "/".join(str(p) for p in err.absolute_path) if err.absolute_path else "/"
        errs.append(LintError(location=loc, message=err.message))
    return errs
