"""Tests for ai_architect_mcp.index.refresh.refresh_repo."""

from pathlib import Path

import numpy as np
import pytest

from ai_architect_mcp.index.embedder import Embedder
from ai_architect_mcp.index.refresh import RefreshStats, refresh_repo
from ai_architect_mcp.index.store import Store

FIX = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


@pytest.fixture()
def store_and_embedder(tmp_path: Path):
    s = Store(db_path=tmp_path / "idx.sqlite")
    s.init_schema()
    return s, _StubEmbedder()


class _StubEmbedder:
    """Deterministic stub: hashes text into a unit vector. Avoids loading the model in unit tests."""
    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, hash(t) % 384] = 1.0
        return out


def test_refresh_indexes_three_markdown_files(store_and_embedder):
    store, emb = store_and_embedder
    stats = refresh_repo(repo_id="sample", root=FIX, store=store, embedder=emb)
    assert isinstance(stats, RefreshStats)
    assert stats.docs_indexed == 3
    assert stats.chunks_indexed >= 6


def test_refresh_skips_non_markdown(tmp_path: Path, store_and_embedder):
    store, emb = store_and_embedder
    repo = tmp_path / "r"
    repo.mkdir()
    (repo / "ok.md").write_text("# A\nx\n", encoding="utf-8")
    (repo / "ignored.txt").write_text("plain text", encoding="utf-8")
    (repo / "image.png").write_bytes(b"\x89PNG")
    stats = refresh_repo(repo_id="r", root=repo, store=store, embedder=emb)
    assert stats.docs_indexed == 1


def test_refresh_is_incremental(store_and_embedder):
    store, emb = store_and_embedder
    refresh_repo(repo_id="sample", root=FIX, store=store, embedder=emb)
    again = refresh_repo(repo_id="sample", root=FIX, store=store, embedder=emb)
    assert again.chunks_indexed == 0
