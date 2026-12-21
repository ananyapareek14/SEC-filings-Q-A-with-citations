"""Chroma vector store with hard metadata filters."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb
import numpy as np

from sec_qa.index.embedder import Embedder
from sec_qa.index.text import chunk_metadata, embedding_text

# Chroma rejects a single add() above its internal limit, so write in slices.
WRITE_BATCH = 512

Filters = dict[str, Any]


def build_where(filters: Filters) -> dict[str, Any] | None:
    """{"ticker": "AAPL", "fiscal_year": [2024, 2025]} -> Chroma where clause (all must match)."""
    clauses = []
    for key, value in filters.items():
        if isinstance(value, list | tuple | set):
            clauses.append({key: {"$in": sorted(value)}})
        else:
            clauses.append({key: {"$eq": value}})
    if not clauses:
        return None
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}


class ChunkStore:
    def __init__(self, index_dir: Path, collection: str) -> None:
        index_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(index_dir))
        self.name = collection

    def _collection(self, create: bool = False):
        if create:
            return self.client.get_or_create_collection(
                self.name, metadata={"hnsw:space": "cosine"}
            )
        return self.client.get_collection(self.name)

    def rebuild(
        self,
        chunks: list[dict[str, Any]],
        embedder: Embedder,
        with_heading_path: bool,
        on_batch=lambda done, total: None,
    ) -> int:
        try:
            self.client.delete_collection(self.name)
        except Exception:  # noqa: BLE001 - nothing to delete on a first build
            pass
        collection = self._collection(create=True)
        for start in range(0, len(chunks), WRITE_BATCH):
            batch = chunks[start : start + WRITE_BATCH]
            vectors = embedder.encode([embedding_text(c, with_heading_path) for c in batch])
            collection.add(
                ids=[c["chunk_id"] for c in batch],
                embeddings=vectors.tolist(),
                documents=[c["text"] for c in batch],
                metadatas=[chunk_metadata(c) for c in batch],
            )
            on_batch(min(start + WRITE_BATCH, len(chunks)), len(chunks))
        return collection.count()

    def count(self) -> int:
        return self._collection().count()

    def query(self, vector: np.ndarray, filters: Filters, k: int) -> list[dict[str, Any]]:
        """Top-k chunks by cosine similarity, among chunks that match every filter."""
        result = self._collection().query(
            query_embeddings=[vector.tolist()],
            n_results=k,
            where=build_where(filters),
            include=["documents", "metadatas", "distances"],
        )
        return [
            {**meta, "text": doc, "score": 1.0 - dist}
            for doc, meta, dist in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0], strict=True
            )
        ]
