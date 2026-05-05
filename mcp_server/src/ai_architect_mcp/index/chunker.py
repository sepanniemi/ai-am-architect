"""Heading-aware markdown chunker.

Boundaries: each H1 section becomes one chunk. Front-matter is parsed
once and attached to every chunk as metadata. The chunk's anchor is
`<path>#<slug-of-heading>`. The chunk_id is a stable 16-char SHA-256
prefix of (repo, anchor) so re-indexing the same path produces the same
ids.

Why H1-level: the spec's outline rules enforce H1 structure across all
templates. Chunking at H1 keeps citations meaningful (one per spec
section) and keeps chunk count modest for laptop-mode embedding.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

import yaml

_FRONT_MATTER = re.compile(r"\A---\s*\n(?P<fm>.*?)\n---\s*\n", re.DOTALL)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    repo: str
    path: str
    heading: str
    anchor: str
    text: str
    front_matter: dict[str, Any] = field(default_factory=dict)


def _slugify(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def _split_front_matter(md: str) -> tuple[dict, str]:
    m = _FRONT_MATTER.match(md)
    if not m:
        return {}, md
    fm = yaml.safe_load(m.group("fm")) or {}
    return fm, md[m.end() :]


def _stable_id(repo: str, anchor: str) -> str:
    return hashlib.sha256(f"{repo}:{anchor}".encode()).hexdigest()[:16]


def chunk_markdown(repo: str, path: str, text: str) -> list[Chunk]:
    if not text.strip():
        return []
    fm, body = _split_front_matter(text)

    sections: list[tuple[str, list[str]]] = []
    current: tuple[str, list[str]] | None = None
    for line in body.splitlines():
        m = re.match(r"^# (?!#)(.+?)\s*$", line)
        if m:
            if current is not None:
                sections.append(current)
            current = (m.group(1), [])
        elif current is not None:
            current[1].append(line)
    if current is not None:
        sections.append(current)

    chunks: list[Chunk] = []
    for heading, lines in sections:
        anchor = f"{path}#{_slugify(heading)}"
        chunk_text = "\n".join(lines).strip()
        chunks.append(
            Chunk(
                chunk_id=_stable_id(repo, anchor),
                repo=repo,
                path=path,
                heading=heading,
                anchor=anchor,
                text=chunk_text,
                front_matter=fm,
            )
        )
    return chunks
