# Plan C — Hybrid index + chunker + embedder + search tools

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the data-plane heart of the MCP: a heading-aware chunker, a local sentence-transformers embedder, a SQLite store combining FTS5 and `sqlite-vec`, and a refresh routine that ingests markdown from a local repo path. Register four MCP tools — `search_docs`, `get_doc`, `find_related_docs`, `find_relevant_nfrs` — that round-trip through the index. End state: `search_docs("payments retry policy")` returns the right chunk above noise on a fixture corpus, with hybrid keyword+vector ranking.

**Architecture:** New `index/` package with four single-responsibility modules. The embedder loads the model lazily and exposes a single `encode(texts) -> np.ndarray` function. The store owns a SQLite file with three tables (`docs`, `chunks` with FTS5, `chunks_vec` with `sqlite-vec`) and a `search_hybrid()` function that runs BM25 and vector queries in parallel and fuses with reciprocal rank fusion (`k = 60`). `refresh.py` walks a repo and upserts chunks; markdown files only — binary types are skipped (per spec §9.5). All search results are citation-ready: `{id, repo, path, anchor, score, snippet}`.

**Tech Stack:** Python 3.11+, `sentence-transformers>=2.5`, `numpy`, `sqlite-vec>=0.1`, the stdlib `sqlite3` module (FTS5 is built into the Python-bundled SQLite on macOS/Linux for 3.11+ binaries; CI uses the system SQLite via `apt`-installed extensions when needed), `pytest`, `pytest-asyncio`. Reuses Plan A's `ci/outline_parser.py` for chunk boundaries.

---

## Spec references

- `docs/superpowers/specs/2026-04-25-ai-architect-system-design.md` §4 (no LLM in MCP), §9.2 (search results shape, content shaping rules), §9.5 (indexing pipeline), §9.6 (index config), §16.1 (index integration tests).

## Dependencies

- **Plan A** for `ci.outline_parser` and the markdown templates.
- **Plan B** for the MCP server, audit emitter, config, and tool registration entrypoint.

## File structure

| Path | Responsibility |
|---|---|
| `mcp_server/src/ai_architect_mcp/index/__init__.py` | Empty |
| `mcp_server/src/ai_architect_mcp/index/chunker.py` | Heading-aware chunking + front-matter extraction |
| `mcp_server/src/ai_architect_mcp/index/embedder.py` | Lazy-loaded sentence-transformers encoder |
| `mcp_server/src/ai_architect_mcp/index/store.py` | SQLite store: schema, upsert, BM25, vector, RRF fusion |
| `mcp_server/src/ai_architect_mcp/index/refresh.py` | Walk a local repo and upsert markdown chunks |
| `mcp_server/src/ai_architect_mcp/search.py` | Tool-layer wrappers (search_docs, find_related_docs, find_relevant_nfrs) |
| `mcp_server/src/ai_architect_mcp/tools.py` | (modify) register the four new tools |
| `mcp_server/tests/fixtures/sample_repo/payments-hld.md` | Search-target fixture |
| `mcp_server/tests/fixtures/sample_repo/payments-lld.md` | Sibling fixture |
| `mcp_server/tests/fixtures/sample_repo/orders-hld.md` | Distractor fixture |
| `mcp_server/tests/fixtures/nfrs/NFR-PERF-014.md` | NFR fixture |
| `mcp_server/tests/test_chunker.py` | Chunker tests |
| `mcp_server/tests/test_embedder.py` | Embedder tests (skipped on CI without model cache) |
| `mcp_server/tests/test_store.py` | Store tests (FTS5, vector, RRF) |
| `mcp_server/tests/test_refresh.py` | Refresh ingest tests |
| `mcp_server/tests/test_search.py` | End-to-end search tool tests |

---

## Task 1: Dependencies + sqlite-vec wiring

**Files:**
- Modify: `mcp_server/pyproject.toml`

- [ ] **Step 1: Add deps to `mcp_server/pyproject.toml` `[project] dependencies`**

Append:

```toml
"sentence-transformers>=2.5,<3",
"numpy>=1.26",
"sqlite-vec>=0.1.3",
```

- [ ] **Step 2: Reinstall**

Run: `pip install -e mcp_server[dev]`
Expected: deps install cleanly.

- [ ] **Step 3: Sanity-check sqlite-vec loading**

```python
import sqlite3, sqlite_vec
con = sqlite3.connect(":memory:")
con.enable_load_extension(True)
sqlite_vec.load(con)
print(con.execute("SELECT vec_version()").fetchone())
```

Expected: prints a version tuple. If extension loading is disabled in the host's Python build, install the `python-sqlite3` package that ships with extension support (Homebrew's `python@3.11` is fine).

- [ ] **Step 4: Commit**

```bash
git add mcp_server/pyproject.toml
git commit -m "chore(mcp): add sentence-transformers, numpy, sqlite-vec deps"
```

---

## Task 2: Chunker — failing tests

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/index/__init__.py` (empty), `mcp_server/tests/test_chunker.py`

- [ ] **Step 1: Empty `index/__init__.py`**

```python
```

- [ ] **Step 2: Write failing tests**

```python
# mcp_server/tests/test_chunker.py
"""Tests for ai_architect_mcp.index.chunker."""

from ai_architect_mcp.index.chunker import Chunk, chunk_markdown


SAMPLE = """\
---
id: SOL-payments-HLD
title: Payments HLD
status: draft
nfrs: [NFR-PERF-014]
---

# Context (C4 L1)

The Payments service accepts card transactions.

# Quality Attributes (FURPS+)

NFR-PERF-014 — checkout p95 latency.
"""


def test_extracts_front_matter():
    chunks = chunk_markdown(repo="r", path="p.md", text=SAMPLE)
    assert chunks[0].front_matter["id"] == "SOL-payments-HLD"
    assert chunks[0].front_matter["nfrs"] == ["NFR-PERF-014"]


def test_one_chunk_per_h1_section():
    chunks = chunk_markdown(repo="r", path="p.md", text=SAMPLE)
    headings = [c.heading for c in chunks]
    assert headings == ["Context (C4 L1)", "Quality Attributes (FURPS+)"]


def test_chunk_anchor_is_path_plus_slug():
    chunks = chunk_markdown(repo="r", path="docs/p.md", text=SAMPLE)
    assert chunks[0].anchor == "docs/p.md#context-c4-l1"


def test_chunk_id_is_stable_hash():
    a = chunk_markdown(repo="r", path="p.md", text=SAMPLE)[0]
    b = chunk_markdown(repo="r", path="p.md", text=SAMPLE)[0]
    assert a.chunk_id == b.chunk_id
    assert len(a.chunk_id) == 16


def test_empty_doc_yields_no_chunks():
    assert chunk_markdown(repo="r", path="x.md", text="") == []
```

- [ ] **Step 3: Run (red)**

Run: `pytest mcp_server/tests/test_chunker.py -v`
Expected: import error.

- [ ] **Step 4: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/index/__init__.py mcp_server/tests/test_chunker.py
git commit -m "test(index): add failing chunker tests"
```

---

## Task 3: Chunker — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/index/chunker.py`

- [ ] **Step 1: Implement chunker**

```python
# mcp_server/src/ai_architect_mcp/index/chunker.py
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
    return fm, md[m.end():]


def _stable_id(repo: str, anchor: str) -> str:
    return hashlib.sha256(f"{repo}:{anchor}".encode("utf-8")).hexdigest()[:16]


def chunk_markdown(repo: str, path: str, text: str) -> list[Chunk]:
    if not text.strip():
        return []
    fm, body = _split_front_matter(text)

    # Walk lines, partition by H1 boundaries.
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
        chunks.append(Chunk(
            chunk_id=_stable_id(repo, anchor),
            repo=repo,
            path=path,
            heading=heading,
            anchor=anchor,
            text=chunk_text,
            front_matter=fm,
        ))
    return chunks
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_chunker.py -v`
Expected: 5 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/index/chunker.py
git commit -m "feat(index): implement heading-aware chunker with stable ids"
```

---

## Task 4: Embedder — failing tests

**Files:**
- Create: `mcp_server/tests/test_embedder.py`

- [ ] **Step 1: Write the failing tests**

```python
# mcp_server/tests/test_embedder.py
"""Embedder tests — skipped if the model is not cached locally.

CI prewarms the model in a setup step; developers can run
    python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
once to cache it.
"""

import os

import numpy as np
import pytest

from ai_architect_mcp.index.embedder import Embedder

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SKIP_NO_CACHE = pytest.mark.skipif(
    os.environ.get("AIA_SKIP_EMBEDDER") == "1",
    reason="AIA_SKIP_EMBEDDER=1",
)


@SKIP_NO_CACHE
def test_encode_returns_unit_normed_vectors():
    e = Embedder(MODEL)
    out = e.encode(["payments retry policy", "user authentication"])
    assert isinstance(out, np.ndarray)
    assert out.shape == (2, 384)
    norms = np.linalg.norm(out, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-3)


@SKIP_NO_CACHE
def test_similar_phrases_score_higher_than_distant():
    e = Embedder(MODEL)
    a, b, c = e.encode([
        "checkout latency at peak load",
        "p95 latency under heavy traffic",
        "color of cherry blossoms in spring",
    ])
    sim_close = float(np.dot(a, b))
    sim_far = float(np.dot(a, c))
    assert sim_close > sim_far


def test_embedder_lazy_init_does_not_load_model_eagerly():
    e = Embedder(MODEL)
    # Accessing the public attribute should not yet have triggered a load.
    assert e._model is None  # type: ignore[attr-defined]
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_embedder.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_embedder.py
git commit -m "test(index): add failing embedder tests"
```

---

## Task 5: Embedder — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/index/embedder.py`

- [ ] **Step 1: Implement embedder**

```python
# mcp_server/src/ai_architect_mcp/index/embedder.py
"""Local sentence-transformers encoder.

The model is loaded lazily on the first encode() call so importing this
module in tests does not pay model-load cost. Outputs are L2-normalized
so dot products equal cosine similarity. CPU-only by default; pass
device='cuda' if the host has a GPU.
"""

from __future__ import annotations

import threading
from typing import Iterable

import numpy as np


class Embedder:
    def __init__(self, model_name: str, device: str = "cpu") -> None:
        self.model_name = model_name
        self.device = device
        self._model = None
        self._lock = threading.Lock()

    def _ensure(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            from sentence_transformers import SentenceTransformer  # local import — heavy
            self._model = SentenceTransformer(self.model_name, device=self.device)

    def encode(self, texts: Iterable[str]) -> np.ndarray:
        self._ensure()
        items = list(texts)
        if not items:
            return np.zeros((0, 384), dtype=np.float32)
        vecs = self._model.encode(  # type: ignore[union-attr]
            items,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vecs.astype(np.float32, copy=False)
```

- [ ] **Step 2: Pre-warm the model cache (one-time, then run tests)**

Run:
```bash
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
pytest mcp_server/tests/test_embedder.py -v
```

Expected: 3 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/index/embedder.py
git commit -m "feat(index): implement lazy sentence-transformers embedder (CPU, L2-normed)"
```

---

## Task 6: Store schema + DDL — failing tests

**Files:**
- Create: `mcp_server/tests/test_store.py`

- [ ] **Step 1: Write failing tests (schema only first)**

```python
# mcp_server/tests/test_store.py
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
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_store.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_store.py
git commit -m "test(index): add failing store tests (schema, BM25, vector, hybrid)"
```

---

## Task 7: Store — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/index/store.py`

- [ ] **Step 1: Implement store**

```python
# mcp_server/src/ai_architect_mcp/index/store.py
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
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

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
        self._con = sqlite3.connect(str(self.db_path))
        self._con.row_factory = sqlite3.Row
        self._con.enable_load_extension(True)
        sqlite_vec.load(self._con)
        self._con.enable_load_extension(False)

    def close(self) -> None:
        self._con.close()

    # ---------------------------- schema ---------------------------------- #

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

    # ---------------------------- upsert ---------------------------------- #

    def upsert_chunks(self, chunks: Iterable[Chunk], embeddings: np.ndarray) -> None:
        chunks = list(chunks)
        if not chunks:
            return
        if embeddings.shape != (len(chunks), 384):
            raise ValueError(f"embedding shape mismatch: {embeddings.shape}")

        cur = self._con.cursor()
        # docs
        seen_doc: set[tuple[str, str]] = set()
        for c in chunks:
            key = (c.repo, c.path)
            if key in seen_doc:
                continue
            seen_doc.add(key)
            cur.execute(
                "INSERT INTO docs(repo, path, front_matter_json) VALUES (?,?,?) "
                "ON CONFLICT(repo, path) DO UPDATE SET front_matter_json=excluded.front_matter_json",
                (c.repo, c.path, json.dumps(c.front_matter, default=str)),
            )

        # chunks (FTS5 has no upsert; delete then insert)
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

    # ---------------------------- read ------------------------------------ #

    def get_doc(self, repo: str, path: str) -> Doc | None:
        row = self._con.execute(
            "SELECT front_matter_json FROM docs WHERE repo=? AND path=?",
            (repo, path),
        ).fetchone()
        if row is None:
            return None
        chunk_rows = self._con.execute(
            "SELECT chunk_id, repo, path, heading, anchor, text FROM chunks WHERE repo=? AND path=?",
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

    # ---------------------------- search ---------------------------------- #

    def search_bm25(self, query: str, top_k: int = 10) -> list[Hit]:
        rows = self._con.execute(
            "SELECT chunk_id, repo, path, heading, anchor, snippet(chunks, 5, '[', ']', '...', 12) AS snip, "
            "       bm25(chunks) AS score "
            "FROM chunks WHERE chunks MATCH ? ORDER BY score LIMIT ?",
            (query, top_k),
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
        # sqlite-vec MATCH syntax for k-NN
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
        # Normalize fused score to (0, 1] using max-rrf — purely cosmetic.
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
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_store.py -v`
Expected: 6 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/index/store.py
git commit -m "feat(index): implement Store (FTS5 + sqlite-vec, hybrid RRF search)"
```

---

## Task 8: Refresh routine — failing tests

**Files:**
- Create: `mcp_server/tests/fixtures/sample_repo/payments-hld.md`, `mcp_server/tests/fixtures/sample_repo/payments-lld.md`, `mcp_server/tests/fixtures/sample_repo/orders-hld.md`, `mcp_server/tests/fixtures/nfrs/NFR-PERF-014.md`, `mcp_server/tests/test_refresh.py`

- [ ] **Step 1: Write fixtures**

`payments-hld.md`:

```markdown
---
id: SOL-payments-HLD
title: Payments HLD
status: draft
nfrs: [NFR-PERF-014]
---

# Context (C4 L1)

The Payments service handles checkout retries with idempotency.

# Quality Attributes (FURPS+)

NFR-PERF-014 — checkout p95 latency.
```

`payments-lld.md`:

```markdown
---
id: SOL-payments-LLD
title: Payments LLD
status: draft
parent_hld: SOL-payments-HLD
---

# Containers (C4 L2)

Payments-api and payments-worker run on Kubernetes with retry policy.

# Failure Modes

PSP timeout: retry with exponential backoff.
```

`orders-hld.md`:

```markdown
---
id: SOL-orders-HLD
title: Orders HLD
status: draft
---

# Context (C4 L1)

The Orders service tracks customer orders. No retry concerns.

# Quality Attributes (FURPS+)

Throughput-bound, not latency-bound.
```

`NFR-PERF-014.md` (place under `mcp_server/tests/fixtures/nfrs/`):

```markdown
---
id: NFR-PERF-014
furps_category: Performance
furps_subcategory: Throughput
title: "Checkout API p95 latency"
fit_criterion: "p95 latency <= 250ms at 500 RPS over a 5-minute window"
priority: must
status: active
schema_version: "1.0"
---

# Description

Checkout flow must remain responsive under load.
```

- [ ] **Step 2: Write failing refresh tests**

```python
# mcp_server/tests/test_refresh.py
"""Tests for ai_architect_mcp.index.refresh.refresh_repo."""

from pathlib import Path

import numpy as np
import pytest

from ai_architect_mcp.index.embedder import Embedder
from ai_architect_mcp.index.refresh import RefreshStats, refresh_repo
from ai_architect_mcp.index.store import Store

FIX = Path(__file__).resolve().parent / "fixtures" / "sample_repo"


@pytest.fixture()
def store_and_embedder(tmp_path: Path) -> tuple[Store, "_StubEmbedder"]:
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
    (repo).mkdir()
    (repo / "ok.md").write_text("# A\nx\n", encoding="utf-8")
    (repo / "ignored.txt").write_text("plain text", encoding="utf-8")
    (repo / "image.png").write_bytes(b"\x89PNG")
    stats = refresh_repo(repo_id="r", root=repo, store=store, embedder=emb)
    assert stats.docs_indexed == 1


def test_refresh_is_incremental(store_and_embedder):
    store, emb = store_and_embedder
    refresh_repo(repo_id="sample", root=FIX, store=store, embedder=emb)
    again = refresh_repo(repo_id="sample", root=FIX, store=store, embedder=emb)
    # No content changed, so nothing should be re-embedded.
    assert again.chunks_indexed == 0
```

- [ ] **Step 3: Run (red)**

Run: `pytest mcp_server/tests/test_refresh.py -v`
Expected: import error.

- [ ] **Step 4: Commit**

```bash
git add mcp_server/tests/fixtures/sample_repo/ mcp_server/tests/fixtures/nfrs/ mcp_server/tests/test_refresh.py
git commit -m "test(index): add fixtures and failing refresh tests"
```

---

## Task 9: Refresh routine — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/index/refresh.py`

- [ ] **Step 1: Implement refresh**

```python
# mcp_server/src/ai_architect_mcp/index/refresh.py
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

    return RefreshStats(docs_seen=docs_seen, docs_indexed=docs_indexed, chunks_indexed=chunks_indexed)
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_refresh.py -v`
Expected: 3 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/index/refresh.py
git commit -m "feat(index): implement incremental refresh with content hashing"
```

---

## Task 10: Search facade — failing tests

**Files:**
- Create: `mcp_server/tests/test_search.py`

- [ ] **Step 1: Write failing tests**

```python
# mcp_server/tests/test_search.py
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
        anchor_path="payments-hld.md", repo="sample", store=store, embedder=emb, top_k=5,
    )
    assert all(h.path != "payments-hld.md" for h in hits)


def test_find_relevant_nfrs_returns_perf_nfr_for_payments_hld(populated):
    store, emb = populated
    hits = find_relevant_nfrs(
        repo="sample", path="payments-hld.md", store=store, embedder=emb, top_k=3,
    )
    assert any("NFR-PERF-014" in h.anchor or "PERF-014" in h.path for h in hits)
```

- [ ] **Step 2: Run (red)**

Run: `pytest mcp_server/tests/test_search.py -v`
Expected: import error.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_search.py
git commit -m "test(search): add failing search facade tests"
```

---

## Task 11: Search facade — implementation

**Files:**
- Create: `mcp_server/src/ai_architect_mcp/search.py`

- [ ] **Step 1: Implement search facade**

```python
# mcp_server/src/ai_architect_mcp/search.py
"""Tool-layer wrappers over the index store.

These functions are the surface the MCP `tools.py` registers. They
return citation-ready records (path + anchor + snippet + score) per the
spec's content-shaping rules.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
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
    def from_store(cls, h: _StoreHit) -> "SearchHit":
        return cls(
            chunk_id=h.chunk_id, repo=h.repo, path=h.path, anchor=h.anchor,
            heading=h.heading, snippet=h.snippet, score=h.score,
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
    return DocRecord(repo=d.repo, path=d.path, front_matter=d.front_matter, body_markdown=body, anchors=anchors)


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
```

- [ ] **Step 2: Run (green)**

Run: `pytest mcp_server/tests/test_search.py -v`
Expected: 4 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/search.py
git commit -m "feat(search): implement search facade (search_docs, get_doc, find_related, find_relevant_nfrs)"
```

---

## Task 12: Wire the four new tools into the server

**Files:**
- Modify: `mcp_server/src/ai_architect_mcp/tools.py`

- [ ] **Step 1: Extend tool registration**

Add inside `register_tools(server)` after the existing tools — keep the existing imports and add:

```python
# imports (top of file)
from ai_architect_mcp.search import (
    SearchHit,
    find_related_docs,
    find_relevant_nfrs,
    get_doc,
    search_docs,
)
from ai_architect_mcp.index.embedder import Embedder
from ai_architect_mcp.index.store import Store
```

Inside `_list_tools`, append:

```python
Tool(
    name="search_docs",
    description="Hybrid keyword + semantic search across indexed Solution Architecture documents.",
    inputSchema={
        "type": "object",
        "required": ["query"],
        "properties": {
            "query": {"type": "string"},
            "repos": {"type": "array", "items": {"type": "string"}, "default": []},
            "top_k": {"type": "integer", "default": 10, "minimum": 1, "maximum": 50},
        },
        "additionalProperties": False,
    },
),
Tool(
    name="get_doc",
    description="Fetch a full Solution Architecture document by arch:// URI.",
    inputSchema={
        "type": "object",
        "required": ["uri"],
        "properties": {"uri": {"type": "string"}},
        "additionalProperties": False,
    },
),
Tool(
    name="find_related_docs",
    description="Return docs related to a given URI by hybrid similarity.",
    inputSchema={
        "type": "object",
        "required": ["uri"],
        "properties": {
            "uri": {"type": "string"},
            "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 25},
        },
        "additionalProperties": False,
    },
),
Tool(
    name="find_relevant_nfrs",
    description="Return NFRs relevant to a given Solution Architecture URI.",
    inputSchema={
        "type": "object",
        "required": ["uri"],
        "properties": {
            "uri": {"type": "string"},
            "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 25},
        },
        "additionalProperties": False,
    },
),
```

Inside `_call_tool`, append before `raise ValueError(...)`:

```python
if name == "search_docs":
    store = _server_store()
    embedder = _server_embedder()
    hits = search_docs(
        arguments["query"], store=store, embedder=embedder,
        repos=arguments.get("repos") or None,
        top_k=int(arguments.get("top_k") or 10),
    )
    payload = {"hits": [hit.__dict__ for hit in hits]}
    _audit_call(name, arguments, started, f"{len(hits)} hits")
    return [TextContent(type="text", text=_json(payload))]

if name == "get_doc":
    from ai_architect_mcp.resources import parse_uri
    repo, path = parse_uri(arguments["uri"])
    doc = get_doc(repo=repo, path=path, store=_server_store())
    payload = doc.__dict__ if doc else {"not_found": True}
    _audit_call(name, arguments, started, "ok" if doc else "not_found")
    return [TextContent(type="text", text=_json(payload))]

if name == "find_related_docs":
    from ai_architect_mcp.resources import parse_uri
    repo, path = parse_uri(arguments["uri"])
    hits = find_related_docs(
        anchor_path=path, repo=repo, store=_server_store(),
        embedder=_server_embedder(), top_k=int(arguments.get("top_k") or 5),
    )
    payload = {"hits": [h.__dict__ for h in hits]}
    _audit_call(name, arguments, started, f"{len(hits)} hits")
    return [TextContent(type="text", text=_json(payload))]

if name == "find_relevant_nfrs":
    from ai_architect_mcp.resources import parse_uri
    repo, path = parse_uri(arguments["uri"])
    hits = find_relevant_nfrs(
        repo=repo, path=path, store=_server_store(),
        embedder=_server_embedder(), top_k=int(arguments.get("top_k") or 5),
    )
    payload = {"hits": [h.__dict__ for h in hits]}
    _audit_call(name, arguments, started, f"{len(hits)} hits")
    return [TextContent(type="text", text=_json(payload))]
```

Add at the bottom of the file:

```python
_STORE: Store | None = None
_EMBEDDER: Embedder | None = None


def _server_store() -> Store:
    global _STORE
    if _STORE is None:
        from ai_architect_mcp.config import load_config
        cfg = load_config()
        _STORE = Store(db_path=cfg.index.db_path)
        _STORE.init_schema()
    return _STORE


def _server_embedder() -> Embedder:
    global _EMBEDDER
    if _EMBEDDER is None:
        from ai_architect_mcp.config import load_config
        cfg = load_config()
        _EMBEDDER = Embedder(cfg.index.embedder)
    return _EMBEDDER
```

- [ ] **Step 2: Commit**

```bash
git add mcp_server/src/ai_architect_mcp/tools.py
git commit -m "feat(mcp): register search_docs, get_doc, find_related_docs, find_relevant_nfrs tools"
```

---

## Task 13: End-to-end smoke through the server

**Files:**
- Modify: `mcp_server/tests/test_server_smoke.py`

- [ ] **Step 1: Add a test that searches through the server**

Append to `test_server_smoke.py`:

```python
@pytest.mark.asyncio
async def test_search_docs_round_trip(running_server: int, tmp_path):
    """End-to-end: refresh a sample repo, then call search_docs via the client."""
    from ai_architect_mcp.config import load_config
    from ai_architect_mcp.index.embedder import Embedder
    from ai_architect_mcp.index.refresh import refresh_repo
    from ai_architect_mcp.index.store import Store

    cfg = load_config()
    store = Store(db_path=cfg.index.db_path)
    store.init_schema()
    repo_root = Path(__file__).resolve().parent / "fixtures" / "sample_repo"
    refresh_repo(repo_id="sample", root=repo_root, store=store, embedder=Embedder(cfg.index.embedder))
    store.close()

    from mcp.client.streamable_http import streamablehttp_client
    from mcp import ClientSession

    async with streamablehttp_client(f"http://127.0.0.1:{running_server}") as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = await session.call_tool("search_docs", {"query": "retry policy", "top_k": 3})
            assert "payments" in res.content[0].text.lower()
```

- [ ] **Step 2: Run all server smokes**

Run: `pytest mcp_server/tests/test_server_smoke.py -v`
Expected: 3 passed.

- [ ] **Step 3: Commit**

```bash
git add mcp_server/tests/test_server_smoke.py
git commit -m "test(mcp): add end-to-end search_docs round-trip"
```

---

## Task 14: Final verification + tag

- [ ] **Step 1: Run the full mcp_server test suite**

Run: `pytest mcp_server/ -v`
Expected: ~32 passed (~12 added by this plan).

- [ ] **Step 2: Lint**

Run: `ruff check mcp_server/ && ruff format --check mcp_server/`
Expected: clean.

- [ ] **Step 3: Tag**

```bash
git tag plan-c-complete
```

---

## Verification

After all tasks complete:

- `pytest mcp_server/` → all green.
- `ai-architect serve` boots, lists 7 tools (3 from Plan B + 4 here).
- A Claude Code session can: `search_docs("retry policy")` → finds the right HLD; `get_doc(arch://sample/payments-hld.md)` → returns front-matter + body; `find_relevant_nfrs(...)` → returns `NFR-PERF-014`.
- `~/.local/state/ai-architect/audit.jsonl` carries one row per tool call, no PATs.

This unblocks Plan D (SCM adapters), where `refresh_repo` switches from filesystem walks to SCM-driven `list_changed_paths` + `fetch_paths`. The store, chunker, embedder, and search facade are unaffected.
