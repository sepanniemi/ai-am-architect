"""Embedder tests — skipped if the model is not cached locally.

CI prewarms the model in a setup step; developers can run
    python -c "from sentence_transformers import SentenceTransformer; \\
               SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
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
    a, b, c = e.encode(
        [
            "checkout latency at peak load",
            "p95 latency under heavy traffic",
            "color of cherry blossoms in spring",
        ]
    )
    sim_close = float(np.dot(a, b))
    sim_far = float(np.dot(a, c))
    assert sim_close > sim_far


def test_embedder_lazy_init_does_not_load_model_eagerly():
    e = Embedder(MODEL)
    assert e._model is None  # type: ignore[attr-defined]
