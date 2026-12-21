"""Local embedding model (BAAI/bge-m3 by default)."""

from __future__ import annotations

from typing import Protocol

import numpy as np

from sec_qa.config import IndexConfig


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray:
        """Return an (n, dim) float array of L2-normalised vectors."""
        ...


class SentenceTransformerEmbedder:
    def __init__(self, cfg: IndexConfig) -> None:
        import torch
        from sentence_transformers import SentenceTransformer

        device = "cuda" if torch.cuda.is_available() else "cpu"
        kwargs = {"torch_dtype": torch.float16} if cfg.fp16 and device == "cuda" else {}
        self.model = SentenceTransformer(cfg.embedding_model, device=device, model_kwargs=kwargs)
        self.model.max_seq_length = cfg.max_seq_length
        self.batch_size = cfg.batch_size
        self.device = device

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.astype(np.float32)
