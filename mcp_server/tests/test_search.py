"""Tests for ai_architect_mcp.search."""

from pathlib import Path

import numpy as np
import pytest
from ai_architect_mcp.index.refresh import refresh_repo
from ai_architect_mcp.index.store import Store
from ai_architect_mcp.search import (
    SearchHit,
    find_related_docs,
    find_relevant_nfrs,
    get_doc,
    search_docs,
)

FIX_REPO = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
FIX_NFR = Path(__file__).resolve().parent / "fixtures" / "nfrs"


class _StubEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, hash(t) % 384] = 1.0
        return out


@pytest.fixture()
def populated(tmp_path: Path):
    store = Store(db_path=tmp_path / "idx.sqlite")
    store.init_schema()
    emb = _StubEmbedder()
    refresh_repo(repo_id="sample", root=FIX_REPO, store=store, embedder=emb)
    refresh_repo(repo_id="nfr-catalog", root=FIX_NFR, store=store, embedder=emb)
    return store, emb


def test_search_docs_finds_payments_for_retry_query(populated):
    store, emb = populated
    hits = search_docs("retry policy idempotency", store=store, embedder=emb, top_k=3)
    assert all(isinstance(h, SearchHit) for h in hits)
    paths = [h.path for h in hits]
    assert any(p.startswith("payments") for p in paths)


def test_get_doc_returns_front_matter_and_body(populated):
    store, _ = populated
    doc = get_doc(repo="sample", path="payments-hld.md", store=store)
    assert doc is not None
    assert doc.front_matter["id"] == "SOL-payments-HLD"
    assert "Context (C4 L1)" in doc.body_markdown


def test_find_related_docs_excludes_the_anchor_doc(populated):
    store, emb = populated
    hits = find_related_docs(
        anchor_path="payments-hld.md",
        repo="sample",
        store=store,
        embedder=emb,
        top_k=5,
    )
    assert all(h.path != "payments-hld.md" for h in hits)


def test_find_relevant_nfrs_returns_perf_nfr_for_payments_hld(populated):
    store, emb = populated
    hits = find_relevant_nfrs(
        repo="sample",
        path="payments-hld.md",
        store=store,
        embedder=emb,
        top_k=3,
    )
    assert any("NFR-PERF-014" in h.anchor or "PERF-014" in h.path for h in hits)
