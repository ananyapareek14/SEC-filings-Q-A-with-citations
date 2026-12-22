"""Build a Retriever, with whatever models and indexes its config needs."""

from __future__ import annotations

import json

from sec_qa.config import ROOT, Config
from sec_qa.index.embedder import SentenceTransformerEmbedder
from sec_qa.index.store import ChunkStore
from sec_qa.retrieve.bm25 import BM25Index
from sec_qa.retrieve.rerank import CrossEncoderScorer
from sec_qa.retrieve.search import Retriever


def load_chunks(data_dir: str) -> list[dict]:
    chunk_dir = (ROOT / data_dir).parent / "chunks"
    return [
        json.loads(line)
        for path in sorted(chunk_dir.glob("*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def build_retriever(cfg: Config) -> Retriever:
    r = cfg.retrieve
    store = ChunkStore(ROOT / cfg.index.index_dir, cfg.index.collection)
    embedder = SentenceTransformerEmbedder(cfg.index) if r.mode != "bm25" else None
    bm25 = None
    if r.mode != "dense":
        bm25 = BM25Index(load_chunks(cfg.ingest.data_dir), cfg.index.embed_heading_path)
    scorer = None
    if r.rerank_model:
        scorer = CrossEncoderScorer(
            r.rerank_model, r.rerank_max_length, r.rerank_batch_size, cfg.index.fp16
        )
    return Retriever(r, store, embedder, bm25, scorer, cfg.index.embed_heading_path)
