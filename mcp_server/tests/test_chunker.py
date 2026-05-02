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
