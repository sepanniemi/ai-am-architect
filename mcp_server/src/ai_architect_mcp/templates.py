"""Loader for templates + their JSON Schemas + outline files.

Resolution order:
  1. $AIA_TOOLS_REPO if set (used in dev / monorepo checkouts)
  2. The package's own bundled templates/ schemas/ (set up via
     setuptools package-data when installed)

Returns frozen dataclass instances; raises TemplateNotFound when a
combination of (level, artifact) does not resolve.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import yaml


class TemplateNotFound(Exception):  # noqa: N818
    """Raised when a requested template/schema/outline cannot be resolved."""


@dataclass(frozen=True)
class TemplateRef:
    level: str
    artifact: str
    body_path: Path
    schema_path: Path
    outline_path: Path


@dataclass(frozen=True)
class Template:
    level: str
    artifact: str
    body: str
    schema: dict
    outline: dict


def _roots() -> list[Path]:
    out: list[Path] = []
    env = os.environ.get("AIA_TOOLS_REPO")
    if env:
        out.append(Path(env))
    # Package-data fallback: assume installed alongside src/ai_architect_mcp/.
    pkg_root = Path(__file__).resolve().parent
    out.append(pkg_root)  # src/ai_architect_mcp/templates/...
    out.append(pkg_root.parent.parent.parent)  # repo root for monorepo dev mode
    return out


def _resolve(level: str, artifact: str) -> TemplateRef:
    for root in _roots():
        body = root / "templates" / level / f"{artifact}.md"
        schema = root / "schemas" / level / f"{artifact}.json"
        outline = root / "templates" / level / f"{artifact}.outline.yaml"
        if body.exists() and schema.exists() and outline.exists():
            return TemplateRef(level, artifact, body, schema, outline)
    raise TemplateNotFound(f"no template for level={level!r} artifact={artifact!r}")


def list_templates(level: str = "solution") -> list[TemplateRef]:
    seen: dict[str, TemplateRef] = {}
    for root in _roots():
        tdir = root / "templates" / level
        if not tdir.is_dir():
            continue
        for body in sorted(tdir.glob("*.md")):
            artifact = body.stem
            if artifact in seen:
                continue
            try:
                seen[artifact] = _resolve(level, artifact)
            except TemplateNotFound:
                continue
    return list(seen.values())


def get_template(level: str, artifact: str) -> Template:
    ref = _resolve(level, artifact)
    return Template(
        level=ref.level,
        artifact=ref.artifact,
        body=ref.body_path.read_text(encoding="utf-8"),
        schema=json.loads(ref.schema_path.read_text(encoding="utf-8")),
        outline=yaml.safe_load(ref.outline_path.read_text(encoding="utf-8")) or {},
    )
