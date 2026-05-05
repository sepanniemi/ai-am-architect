"""Walk a local repo and upsert markdown chunks into the index.

Incremental: a fingerprint table tracks the (repo, path, sha256) of the
last-indexed content. Files whose hash matches the prior fingerprint are
skipped — this keeps re-runs cheap.

Plan D plugs the SCM adapter in front of this routine; the function
signature stays the same.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from ai_architect_mcp.index.chunker import Chunk, chunk_markdown
from ai_architect_mcp.index.store import Store


class _Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray: ...


@dataclass(frozen=True)
class RefreshStats:
    docs_seen: int
    docs_indexed: int
    chunks_indexed: int


def _ensure_fingerprint_table(store: Store) -> None:
    store._con.execute(
        "CREATE TABLE IF NOT EXISTS file_fingerprints ("
        " repo TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL,"
        " PRIMARY KEY (repo, path))"
    )
    store._con.commit()


def _hash(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def refresh_repo(
    *,
    repo_id: str,
    root: Path,
    store: Store,
    embedder: _Embedder,
) -> RefreshStats:
    _ensure_fingerprint_table(store)
    cursor = store._con.cursor()

    docs_seen = 0
    docs_indexed = 0
    chunks_indexed = 0

    for md_path in sorted(Path(root).rglob("*.md")):
        rel = md_path.relative_to(root).as_posix()
        docs_seen += 1
        body = md_path.read_bytes()
        sha = _hash(body)

        prior = cursor.execute(
            "SELECT sha256 FROM file_fingerprints WHERE repo=? AND path=?", (repo_id, rel)
        ).fetchone()
        if prior is not None and prior["sha256"] == sha:
            continue

        chunks: list[Chunk] = chunk_markdown(repo=repo_id, path=rel, text=body.decode("utf-8"))
        if not chunks:
            continue
        embs = embedder.encode([c.text for c in chunks])
        store.upsert_chunks(chunks, embs)

        cursor.execute(
            "INSERT INTO file_fingerprints(repo, path, sha256) VALUES (?,?,?) "
            "ON CONFLICT(repo, path) DO UPDATE SET sha256=excluded.sha256",
            (repo_id, rel, sha),
        )
        store._con.commit()

        docs_indexed += 1
        chunks_indexed += len(chunks)

    return RefreshStats(
        docs_seen=docs_seen, docs_indexed=docs_indexed, chunks_indexed=chunks_indexed
    )


# ---- SCM-backed incremental refresh ------------------------------------

from ai_architect_mcp.scm.base import SCMAdapter  # noqa: E402 (circular-safe at runtime)


def _ensure_cursor_table(store: Store) -> None:
    store._con.execute(
        "CREATE TABLE IF NOT EXISTS scm_cursor ("
        "  repo TEXT PRIMARY KEY,"
        "  last_commit TEXT NOT NULL"
        ")"
    )
    store._con.commit()


def _cursor(store: Store, repo_id: str) -> str:
    _ensure_cursor_table(store)
    row = store._con.execute(
        "SELECT last_commit FROM scm_cursor WHERE repo=?", (repo_id,)
    ).fetchone()
    return row["last_commit"] if row else ""


def _set_cursor(store: Store, repo_id: str, sha: str) -> None:
    _ensure_cursor_table(store)
    store._con.execute(
        "INSERT INTO scm_cursor(repo, last_commit) VALUES (?,?) "
        "ON CONFLICT(repo) DO UPDATE SET last_commit=excluded.last_commit",
        (repo_id, sha),
    )
    store._con.commit()


def refresh_repo_via_scm(
    *,
    repo_id: str,
    scm_repo: str,
    adapter: SCMAdapter,
    store: Store,
    embedder: _Embedder,
    branch: str = "main",
) -> RefreshStats:
    """Pull markdown changes since the last refresh and index them."""
    head = adapter.latest_commit(scm_repo, branch=branch)
    last = _cursor(store, repo_id)
    if last == head:
        return RefreshStats(docs_seen=0, docs_indexed=0, chunks_indexed=0)

    changed = adapter.list_changed_paths(scm_repo, before=last, after=head)
    md_paths = [
        c.path for c in changed
        if c.path.endswith(".md") and c.change_type != "removed"
    ]
    files = adapter.fetch_paths(scm_repo, ref=head, paths=md_paths) if md_paths else {}

    docs_indexed = 0
    chunks_indexed = 0
    for path, blob in files.items():
        chunks = chunk_markdown(
            repo=repo_id, path=path, text=blob.decode("utf-8", errors="replace")
        )
        if not chunks:
            continue
        embs = embedder.encode([c.text for c in chunks])
        store.upsert_chunks(chunks, embs)
        docs_indexed += 1
        chunks_indexed += len(chunks)

    _set_cursor(store, repo_id, head)
    return RefreshStats(
        docs_seen=len(md_paths), docs_indexed=docs_indexed, chunks_indexed=chunks_indexed
    )
