"""Tests for ai_architect_mcp.index.store."""

from pathlib import Path

import numpy as np
import pytest

from ai_architect_mcp.index.chunker import Chunk
from ai_architect_mcp.index.store import Store


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    s = Store(db_path=tmp_path / "idx.sqlite")
    s.init_schema()
    return s


def _chunk(i: int, text: str, path: str = "p.md") -> Chunk:
    return Chunk(
        chunk_id=f"id{i:04d}".ljust(16, "x"),
        repo="r",
        path=path,
        heading=f"H{i}",
        anchor=f"{path}#h{i}",
        text=text,
        front_matter={"id": f"DOC-{i}"},
    )


def test_init_schema_idempotent(store: Store):
    store.init_schema()  # second call must not error


def test_upsert_then_get_doc_roundtrip(store: Store):
    c = _chunk(1, "alpha bravo charlie")
    store.upsert_chunks([c], embeddings=np.zeros((1, 384), dtype=np.float32))
    doc = store.get_doc(repo="r", path="p.md")
    assert doc is not None
    assert doc.chunks[0].text == "alpha bravo charlie"


def test_bm25_keyword_match_ranks_higher(store: Store):
    cs = [
        _chunk(1, "checkout retry policy with idempotency"),
        _chunk(2, "color of cherry blossoms", path="q.md"),
    ]
    store.upsert_chunks(cs, embeddings=np.zeros((2, 384), dtype=np.float32))
    hits = store.search_bm25("retry policy", top_k=5)
    assert hits[0].chunk_id == cs[0].chunk_id


def test_vector_search_finds_nearest(store: Store):
    cs = [_chunk(i, f"text {i}") for i in (1, 2, 3)]
    embs = np.zeros((3, 384), dtype=np.float32)
    embs[0, 0] = 1.0
    embs[1, 1] = 1.0
    embs[2, 0] = 0.9
    embs[2, 1] = 0.1
    embs = embs / np.linalg.norm(embs, axis=1, keepdims=True)
    store.upsert_chunks(cs, embeddings=embs)
    q = embs[0]   # closest to chunk 1, then chunk 3
    hits = store.search_vector(q, top_k=2)
    ids = [h.chunk_id for h in hits]
    assert ids[0] == cs[0].chunk_id
    assert ids[1] == cs[2].chunk_id


def test_hybrid_search_combines_via_rrf(store: Store):
    cs = [
        _chunk(1, "checkout retry policy with idempotency"),
        _chunk(2, "user authentication and SSO", path="q.md"),
    ]
    embs = np.zeros((2, 384), dtype=np.float32)
    embs[0, 0] = 1.0
    embs[1, 1] = 1.0
    store.upsert_chunks(cs, embeddings=embs)

    q_vec = embs[0]
    hits = store.search_hybrid("retry policy", q_vec, top_k=2, k_rrf=60)
    assert hits[0].chunk_id == cs[0].chunk_id
    assert all(0.0 < h.score <= 1.0 for h in hits)
