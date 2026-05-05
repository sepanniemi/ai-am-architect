"""Tool-layer wrappers over the index store.

These functions are the surface the MCP `tools.py` registers. They
return citation-ready records (path + anchor + snippet + score) per the
spec's content-shaping rules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from ai_architect_mcp.index.store import Doc as _StoreDoc
from ai_architect_mcp.index.store import Hit as _StoreHit
from ai_architect_mcp.index.store import Store


class _Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    repo: str
    path: str
    anchor: str
    heading: str
    snippet: str
    score: float

    @classmethod
    def from_store(cls, h: _StoreHit) -> SearchHit:
        return cls(
            chunk_id=h.chunk_id,
            repo=h.repo,
            path=h.path,
            anchor=h.anchor,
            heading=h.heading,
            snippet=h.snippet,
            score=h.score,
        )


@dataclass(frozen=True)
class DocRecord:
    repo: str
    path: str
    front_matter: dict
    body_markdown: str
    anchors: list[str]


def search_docs(
    query: str,
    *,
    store: Store,
    embedder: _Embedder,
    repos: list[str] | None = None,
    top_k: int = 10,
    k_rrf: int = 60,
) -> list[SearchHit]:
    q_vec = embedder.encode([query])[0]
    raw = store.search_hybrid(query, q_vec, top_k=top_k * 2, k_rrf=k_rrf)
    if repos:
        raw = [h for h in raw if h.repo in repos]
    return [SearchHit.from_store(h) for h in raw[:top_k]]


def get_doc(*, repo: str, path: str, store: Store) -> DocRecord | None:
    d: _StoreDoc | None = store.get_doc(repo=repo, path=path)
    if d is None:
        return None
    body = "\n\n".join(f"# {c.heading}\n{c.text}" for c in d.chunks)
    anchors = [c.anchor for c in d.chunks]
    return DocRecord(
        repo=d.repo,
        path=d.path,
        front_matter=d.front_matter,
        body_markdown=body,
        anchors=anchors,
    )


def find_related_docs(
    *,
    anchor_path: str,
    repo: str,
    store: Store,
    embedder: _Embedder,
    top_k: int = 5,
) -> list[SearchHit]:
    seed = store.get_doc(repo=repo, path=anchor_path)
    if seed is None:
        return []
    seed_text = "\n".join(c.text for c in seed.chunks)
    q_vec = embedder.encode([seed_text])[0]
    hits = store.search_hybrid(seed_text[:200], q_vec, top_k=top_k * 3)
    out = [SearchHit.from_store(h) for h in hits if not (h.repo == repo and h.path == anchor_path)]
    return out[:top_k]


def find_relevant_nfrs(
    *,
    repo: str,
    path: str,
    store: Store,
    embedder: _Embedder,
    top_k: int = 5,
) -> list[SearchHit]:
    """Same shape as related-docs but scoped to nfr-catalog repo by convention."""
    hits = find_related_docs(
        anchor_path=path, repo=repo, store=store, embedder=embedder, top_k=top_k * 3
    )
    nfr_hits = [h for h in hits if h.repo == "nfr-catalog"]
    return nfr_hits[:top_k]
