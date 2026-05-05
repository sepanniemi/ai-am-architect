"""Local sentence-transformers encoder.

The model is loaded lazily on the first encode() call so importing this
module in tests does not pay model-load cost. Outputs are L2-normalized
so dot products equal cosine similarity. CPU-only by default; pass
device='cuda' if the host has a GPU.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable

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
