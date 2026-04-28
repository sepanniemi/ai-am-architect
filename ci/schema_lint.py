"""Validate a markdown doc against its JSON Schema and outline.

Resolves the schema + outline by template family from a path convention:
    templates/solution/<artifact>.md
    schemas/solution/<artifact>.json
    templates/solution/<artifact>.outline.yaml

The artifact is inferred from the doc's front-matter `id` field,
which encodes the artifact type (HLD | LLD | IMPL | ADR).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator
from jsonschema.validators import RefResolver

from ci.outline_parser import parse_headings

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = REPO_ROOT / "schemas"
TEMPLATES_DIR = REPO_ROOT / "templates"

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)
_ARTIFACT_FROM_ID = re.compile(r"-(HLD|LLD|IMPL|ADR)(?:-[0-9]+)?$")


@dataclass(frozen=True)
class LintError:
    kind: str  # "schema" | "outline" | "structure"
    location: str  # JSON pointer or heading name
    message: str


def _read_text(path: Path) -> str:
    if not path.exists():
        raise FileNotFoundError(path)
    return path.read_text(encoding="utf-8")


def _split_front_matter(md: str) -> tuple[dict, str]:
    m = _FRONT_MATTER.match(md)
    if not m:
        raise ValueError("missing YAML front-matter")
    fm = yaml.safe_load(m.group("fm")) or {}
    body = md[m.end() :]
    return fm, body


def _artifact_for_id(doc_id: str) -> str:
    m = _ARTIFACT_FROM_ID.search(doc_id or "")
    if not m:
        raise ValueError(f"cannot infer artifact from id={doc_id!r}")
    return m.group(1).lower()


def _load_schema(artifact: str) -> tuple[dict, RefResolver]:
    schema_path = SCHEMAS_DIR / "solution" / f"{artifact}.json"
    types_path = SCHEMAS_DIR / "_common" / "types.json"
    schema = json.loads(_read_text(schema_path))
    types_schema = json.loads(_read_text(types_path))
    # Pre-populate store so $id-based $refs resolve locally without HTTP.
    store = {types_schema["$id"]: types_schema}
    resolver = RefResolver(
        base_uri=schema_path.as_uri(),
        referrer=schema,
        store=store,
    )
    return schema, resolver


def _load_outline(artifact: str) -> dict:
    outline_path = TEMPLATES_DIR / "solution" / f"{artifact}.outline.yaml"
    return yaml.safe_load(_read_text(outline_path)) or {}


def _validate_schema(fm: dict, schema: dict, resolver: RefResolver) -> list[LintError]:
    validator = Draft202012Validator(schema, resolver=resolver)
    errors: list[LintError] = []
    for err in validator.iter_errors(fm):
        loc = "/" + "/".join(str(p) for p in err.absolute_path) if err.absolute_path else "/"
        errors.append(LintError(kind="schema", location=loc, message=err.message))
    return errors


def _section_body(md: str, h1: str) -> str:
    """Return the text under a given H1 up to the next H1."""
    pattern = re.compile(rf"(?ms)^# {re.escape(h1)}\s*$(.*?)(?=^# |\Z)")
    m = pattern.search(md)
    return m.group(1) if m else ""


def _validate_outline(body: str, outline: dict) -> list[LintError]:
    required = list(outline.get("required_h1") or [])
    headings = [h for level, h in parse_headings(body) if level == "h1"]
    errors: list[LintError] = []

    idx = 0
    for req in required:
        try:
            found = headings.index(req, idx)
            idx = found + 1
        except ValueError:
            errors.append(
                LintError(
                    kind="outline",
                    location=req,
                    message=f"missing required H1 heading: {req!r}",
                )
            )

    for rule in outline.get("content_rules") or []:
        section = rule.get("section")
        include = rule.get("require_plantuml_include")
        if include and section in headings:
            section_text = _section_body(body, section)
            if include not in section_text:
                errors.append(
                    LintError(
                        kind="outline",
                        location=section,
                        message=(
                            f"section {section!r} must contain a PlantUML block"
                            f" with !include {include}"
                        ),
                    )
                )
    return errors


def lint_doc(path: Path) -> list[LintError]:
    md = _read_text(Path(path))
    fm, body = _split_front_matter(md)
    artifact = _artifact_for_id(fm.get("id", ""))
    schema, resolver = _load_schema(artifact)
    outline = _load_outline(artifact)

    errors = _validate_schema(fm, schema, resolver)
    errors += _validate_outline(body, outline)
    return errors
