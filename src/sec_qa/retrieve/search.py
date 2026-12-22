"""One entry point for retrieval: dense, bm25 or hybrid (reciprocal rank fusion)."""

from __future__ import annotations

import logging
from itertools import zip_longest
from typing import Any

from sec_qa.config import RetrieveConfig
from sec_qa.index.embedder import Embedder
from sec_qa.index.store import ChunkStore, Filters
from sec_qa.index.text import embedding_text
from sec_qa.retrieve.bm25 import BM25Index
from sec_qa.retrieve.rerank import Scorer, rerank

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
        scorer: Scorer | None = None,
        with_heading_path: bool = True,
    ) -> None:
        if cfg.mode not in MODES:
            raise ValueError(f"retrieve.mode must be one of {MODES}, got {cfg.mode!r}")
        if cfg.mode != "bm25" and embedder is None:
            raise ValueError(f"mode {cfg.mode!r} needs an embedder")
        if cfg.mode != "dense" and bm25 is None:
            raise ValueError(f"mode {cfg.mode!r} needs a BM25 index")
        if bool(cfg.rerank_model) != (scorer is not None):
            raise ValueError("retrieve.rerank_model and the scorer must be given together")
        self.cfg, self.store, self.embedder, self.bm25 = cfg, store, embedder, bm25
        self.scorer, self.with_heading_path = scorer, with_heading_path

    def search(self, question: str, filters: Filters) -> list[dict[str, Any]]:
        # With a reranker the first stage returns a wider list; the reranker cuts it to top_k.
        wanted = self.cfg.rerank_candidates if self.scorer else self.cfg.top_k
        hits = self._first_stage(question, filters, wanted)
        if self.scorer:
            passages = [embedding_text(h, self.with_heading_path) for h in hits]
            hits = rerank(question, hits, passages, self.scorer, self.cfg.top_k)
        log.info(
            "mode=%s rerank=%s filters=%s chunks=%d",
            self.cfg.mode, bool(self.scorer), filters, len(hits),
        )  # fmt: skip
        return hits

    def search_groups(self, question: str, groups: list[Filters]) -> list[dict[str, Any]]:
        """Search each filing separately so one cannot crowd out another, then interleave."""
        if len(groups) == 1:
            return self.search(question, groups[0])
        keep = max(self.cfg.min_per_group, self.cfg.top_k // len(groups))
        ranked = [self.search(question, group)[:keep] for group in groups]
        return [hit for tier in zip_longest(*ranked) for hit in tier if hit is not None]

    def _first_stage(self, question: str, filters: Filters, top_k: int) -> list[dict[str, Any]]:
        mode, pool = self.cfg.mode, max(self.cfg.candidates, top_k)
        if mode == "dense":
            return self._dense(question, filters, top_k)
        if mode == "bm25":
            return self.bm25.search(question, filters, top_k)
        return reciprocal_rank_fusion(
            [self._dense(question, filters, pool), self.bm25.search(question, filters, pool)],
            self.cfg.rrf_k,
            top_k,
        )

    def _dense(self, question: str, filters: Filters, k: int) -> list[dict[str, Any]]:
        return self.store.query(self.embedder.encode([question])[0], filters, k)
