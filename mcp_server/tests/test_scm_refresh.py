"""Tests for refresh_repo_via_scm — uses an in-memory fake adapter."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np
from ai_architect_mcp.index.refresh import RefreshStats, refresh_repo_via_scm
from ai_architect_mcp.index.store import Store
from ai_architect_mcp.scm.base import ChangedPath, WebhookEvent


class FakeAdapter:
    name = "fake"

    def __init__(self, files: dict[str, bytes], head: str = "sha-1") -> None:
        self.files = files
        self.head = head

    def verify_webhook(self, headers: Mapping[str, str], body: bytes) -> WebhookEvent:
        raise NotImplementedError

    def post_pr_comment(self, repo: str, pr_id: str, body: str) -> None:
        raise NotImplementedError

    def latest_commit(self, repo: str, branch: str = "main") -> str:
        return self.head

    def list_changed_paths(self, repo: str, before: str, after: str) -> list[ChangedPath]:
        if before == "":
            return [ChangedPath(path=p, change_type="added") for p in self.files]
        return []

    def fetch_paths(self, repo: str, ref: str, paths: list[str]) -> dict[str, bytes]:
        return {p: self.files[p] for p in paths if p in self.files}


class _StubEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), 384), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i, hash(t) % 384] = 1.0
        return out


def test_initial_refresh_indexes_all_markdown(tmp_path: Path):
    store = Store(db_path=tmp_path / "i.sqlite")
    store.init_schema()
    files = {
        "hld.md": b"---\nid: SOL-x-HLD\n---\n# Context (C4 L1)\nhello\n",
        "skip.bin": b"\x00\x01",
    }
    adapter = FakeAdapter(files=files)
    stats = refresh_repo_via_scm(
        repo_id="solution-x",
        scm_repo="A/x",
        adapter=adapter,
        store=store,
        embedder=_StubEmbedder(),
    )
    assert isinstance(stats, RefreshStats)
    assert stats.docs_indexed == 1
    assert stats.chunks_indexed >= 1


def test_subsequent_refresh_with_no_changes_is_noop(tmp_path: Path):
    store = Store(db_path=tmp_path / "i.sqlite")
    store.init_schema()
    files = {"hld.md": b"---\nid: SOL-x-HLD\n---\n# C\nbody\n"}
    adapter = FakeAdapter(files=files)
    refresh_repo_via_scm(
        repo_id="x", scm_repo="A/x", adapter=adapter, store=store, embedder=_StubEmbedder()
    )
    again = refresh_repo_via_scm(
        repo_id="x", scm_repo="A/x", adapter=adapter, store=store, embedder=_StubEmbedder()
    )
    assert again.docs_indexed == 0
