"""MCP-side wrapper over ci.schema_lint.lint_doc.

Adapts LintError dataclass output to the JSON shape the MCP tool
returns to harnesses: {ok, errors: [{kind, location, message}]}.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

# Make the repo's `ci/` package importable when run from a checkout.
_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from ci.schema_lint import lint_doc  # noqa: E402


@dataclass(frozen=True)
class ValidationResult:
    ok: bool
    errors: list[dict]


def validate(path: str | Path) -> ValidationResult:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    raw = lint_doc(p)
    errs = [{"kind": e.kind, "location": e.location, "message": e.message} for e in raw]
    return ValidationResult(ok=not errs, errors=errs)
