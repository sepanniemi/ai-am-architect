"""SQLite store: docs, FTS5 chunks, sqlite-vec chunks_vec, hybrid search.

Schema:
    docs(repo, path, front_matter_json)            primary key (repo, path)
    chunks(chunk_id, repo, path, heading, anchor, text)   FTS5 virtual table
    chunks_vec(chunk_id, embedding)                       sqlite-vec virtual table

Hybrid search runs BM25 (FTS5) and vector search in parallel and fuses
ranks using reciprocal rank fusion: score = sum(1 / (k + rank)) over
each list. Default k = 60 (the spec's value).
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sqlite_vec

from ai_architect_mcp.index.chunker import Chunk


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    repo: str
    path: str
    heading: str
    anchor: str
    snippet: str
    score: float


@dataclass(frozen=True)
class Doc:
    repo: str
    path: str
    front_matter: dict
    chunks: list[Chunk]


class Store:
    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.enable_load_extension(True)
        sqlite_vec.load(self._con)
        self._con.enable_load_extension(False)

    def close(self) -> None:
        self._con.close()

    # ----------------------------- schema ---------------------------------- #

    def init_schema(self) -> None:
        cur = self._con.cursor()
        cur.executescript("""
        CREATE TABLE IF NOT EXISTS docs (
            repo TEXT NOT NULL,
            path TEXT NOT NULL,
            front_matter_json TEXT NOT NULL,
            PRIMARY KEY (repo, path)
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks USING fts5 (
            chunk_id UNINDEXED,
            repo UNINDEXED,
            path UNINDEXED,
            heading,
            anchor UNINDEXED,
            text,
            tokenize = 'porter ascii'
        );
        """)
        cur.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0("
            "chunk_id TEXT PRIMARY KEY, embedding float[384])"
        )
        self._con.commit()

    # ----------------------------- upsert ---------------------------------- #

    def upsert_chunks(self, chunks: Iterable[Chunk], embeddings: np.ndarray) -> None:
        chunks = list(chunks)
        if not chunks:
            return
        if embeddings.shape != (len(chunks), 384):
            raise ValueError(f"embedding shape mismatch: {embeddings.shape}")

        cur = self._con.cursor()
        seen_doc: set[tuple[str, str]] = set()
        for c in chunks:
            key = (c.repo, c.path)
            if key in seen_doc:
                continue
            seen_doc.add(key)
            cur.execute(
                "INSERT INTO docs(repo, path, front_matter_json) VALUES (?,?,?) "
                "ON CONFLICT(repo, path) DO UPDATE SET "
                "front_matter_json=excluded.front_matter_json",
                (c.repo, c.path, json.dumps(c.front_matter, default=str)),
            )

        ids = [c.chunk_id for c in chunks]
        placeholders = ",".join(["?"] * len(ids))
        cur.execute(f"DELETE FROM chunks WHERE chunk_id IN ({placeholders})", ids)
        cur.execute(f"DELETE FROM chunks_vec WHERE chunk_id IN ({placeholders})", ids)

        cur.executemany(
            "INSERT INTO chunks(chunk_id, repo, path, heading, anchor, text) VALUES (?,?,?,?,?,?)",
            [(c.chunk_id, c.repo, c.path, c.heading, c.anchor, c.text) for c in chunks],
        )
        cur.executemany(
            "INSERT INTO chunks_vec(chunk_id, embedding) VALUES (?, ?)",
            [(chunks[i].chunk_id, embeddings[i].tobytes()) for i in range(len(chunks))],
        )
        self._con.commit()

    # ----------------------------- read ----------------------------------- #

    def get_doc(self, repo: str, path: str) -> Doc | None:
        row = self._con.execute(
            "SELECT front_matter_json FROM docs WHERE repo=? AND path=?",
            (repo, path),
        ).fetchone()
        if row is None:
            return None
        chunk_rows = self._con.execute(
            "SELECT chunk_id, repo, path, heading, anchor, text "
            "FROM chunks WHERE repo=? AND path=?",
            (repo, path),
        ).fetchall()
        chunks = [
            Chunk(
                chunk_id=r["chunk_id"],
                repo=r["repo"],
                path=r["path"],
                heading=r["heading"],
                anchor=r["anchor"],
                text=r["text"],
                front_matter=json.loads(row["front_matter_json"]),
            )
            for r in chunk_rows
        ]
        return Doc(
            repo=repo,
            path=path,
            front_matter=json.loads(row["front_matter_json"]),
            chunks=chunks,
        )

    # ----------------------------- search ---------------------------------- #

    @staticmethod
    def _fts5_query(q: str) -> str:
        # Strip non-word chars to avoid FTS5 syntax errors on arbitrary text
        tokens = re.findall(r"\w+", q)
        return " ".join(tokens) if tokens else '""'

    def search_bm25(self, query: str, top_k: int = 10) -> list[Hit]:
        safe_q = self._fts5_query(query)
        rows = self._con.execute(
            "SELECT chunk_id, repo, path, heading, anchor, "
            "       snippet(chunks, 5, '[', ']', '...', 12) AS snip, "
            "       bm25(chunks) AS score "
            "FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT ?",
            (safe_q, top_k),
        ).fetchall()
        return [
            Hit(
                chunk_id=r["chunk_id"],
                repo=r["repo"],
                path=r["path"],
                heading=r["heading"],
                anchor=r["anchor"],
                snippet=r["snip"] or "",
                score=float(-r["score"]),  # bm25() returns lower=better; invert for callers
            )
            for r in rows
        ]

    def search_vector(self, query_vec: np.ndarray, top_k: int = 10) -> list[Hit]:
        rows = self._con.execute(
            "SELECT v.chunk_id, c.repo, c.path, c.heading, c.anchor, "
            "       substr(c.text, 1, 120) AS snip, distance "
            "FROM chunks_vec v JOIN chunks c ON c.chunk_id = v.chunk_id "
            "WHERE v.embedding MATCH ? AND k = ? "
            "ORDER BY distance",
            (query_vec.astype(np.float32).tobytes(), top_k),
        ).fetchall()
        return [
            Hit(
                chunk_id=r["chunk_id"],
                repo=r["repo"],
                path=r["path"],
                heading=r["heading"],
                anchor=r["anchor"],
                snippet=r["snip"] or "",
                score=1.0 - float(r["distance"]),  # cosine similarity
            )
            for r in rows
        ]

    def search_hybrid(
        self, query: str, query_vec: np.ndarray, *, top_k: int = 10, k_rrf: int = 60
    ) -> list[Hit]:
        bm = self.search_bm25(query, top_k=top_k * 2)
        vec = self.search_vector(query_vec, top_k=top_k * 2)
        rrf: dict[str, float] = {}
        snippets: dict[str, Hit] = {}
        for rank, h in enumerate(bm):
            rrf[h.chunk_id] = rrf.get(h.chunk_id, 0.0) + 1.0 / (k_rrf + rank + 1)
            snippets.setdefault(h.chunk_id, h)
        for rank, h in enumerate(vec):
            rrf[h.chunk_id] = rrf.get(h.chunk_id, 0.0) + 1.0 / (k_rrf + rank + 1)
            snippets.setdefault(h.chunk_id, h)

        merged = sorted(rrf.items(), key=lambda kv: -kv[1])[:top_k]
        max_score = merged[0][1] if merged else 1.0
        return [
            Hit(
                chunk_id=cid,
                repo=snippets[cid].repo,
                path=snippets[cid].path,
                heading=snippets[cid].heading,
                anchor=snippets[cid].anchor,
                snippet=snippets[cid].snippet,
                score=score / max_score,
            )
            for cid, score in merged
        ]
