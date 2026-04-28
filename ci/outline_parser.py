"""Parse ordered H1/H2 headings out of a markdown document.

YAML front-matter (--- ... ---) is skipped. Headings deeper than H2 are
ignored — only the structural outline matters for template enforcement.
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt

_FRONT_MATTER = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.DOTALL)


def _strip_front_matter(md: str) -> str:
    return _FRONT_MATTER.sub("", md, count=1)


def parse_headings(md: str) -> list[tuple[str, str]]:
    """Return [(level, text), ...] for H1 and H2 only, document order."""
    if not md.strip():
        return []
    body = _strip_front_matter(md)
    parser = MarkdownIt()
    tokens = parser.parse(body)
    out: list[tuple[str, str]] = []
    pending_level: str | None = None
    for tok in tokens:
        if tok.type == "heading_open" and tok.tag in ("h1", "h2"):
            pending_level = tok.tag
        elif tok.type == "inline" and pending_level:
            out.append((pending_level, tok.content.strip()))
            pending_level = None
        elif tok.type == "heading_close":
            pending_level = None
    return out
