"""One entry point for retrieval: dense, bm25 or hybrid (reciprocal rank fusion)."""

from __future__ import annotations

import logging
from typing import Any

from sec_qa.config import RetrieveConfig
from sec_qa.index.embedder import Embedder
from sec_qa.index.store import ChunkStore, Filters
from sec_qa.retrieve.bm25 import BM25Index

log = logging.getLogger(__name__)

MODES = ("dense", "bm25", "hybrid")


def reciprocal_rank_fusion(
    rankings: list[list[dict[str, Any]]], rrf_k: int, top_k: int
) -> list[dict[str, Any]]:
    """Merge ranked lists: each chunk scores sum(1 / (rrf_k + rank)) over the lists it is in."""
    scores: dict[str, float] = {}
    by_id: dict[str, dict[str, Any]] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            cid = chunk["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
            by_id.setdefault(cid, chunk)
    ordered = sorted(scores, key=lambda cid: -scores[cid])[:top_k]
    return [{**by_id[cid], "score": scores[cid]} for cid in ordered]


class Retriever:
    def __init__(
        self,
        cfg: RetrieveConfig,
        store: ChunkStore,
        embedder: Embedder | None,
        bm25: BM25Index | None,
    ) -> None:
        if cfg.mode not in MODES:
            raise ValueError(f"retrieve.mode must be one of {MODES}, got {cfg.mode!r}")
        if cfg.mode != "bm25" and embedder is None:
            raise ValueError(f"mode {cfg.mode!r} needs an embedder")
        if cfg.mode != "dense" and bm25 is None:
            raise ValueError(f"mode {cfg.mode!r} needs a BM25 index")
        self.cfg, self.store, self.embedder, self.bm25 = cfg, store, embedder, bm25

    def search(self, question: str, filters: Filters) -> list[dict[str, Any]]:
        mode, top_k, pool = self.cfg.mode, self.cfg.top_k, self.cfg.candidates
        if mode == "dense":
            hits = self._dense(question, filters, top_k)
        elif mode == "bm25":
            hits = self.bm25.search(question, filters, top_k)
        else:
            hits = reciprocal_rank_fusion(
                [self._dense(question, filters, pool), self.bm25.search(question, filters, pool)],
                self.cfg.rrf_k,
                top_k,
            )
        log.info("mode=%s filters=%s chunks=%d", mode, filters, len(hits))
        return hits

    def _dense(self, question: str, filters: Filters, k: int) -> list[dict[str, Any]]:
        return self.store.query(self.embedder.encode([question])[0], filters, k)
