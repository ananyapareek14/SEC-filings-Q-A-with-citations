"""Build a Retriever, with whatever models and indexes its config needs."""

from __future__ import annotations

import json
from dataclasses import fields

from sec_qa.config import ROOT, Config
from sec_qa.index.embedder import SentenceTransformerEmbedder
from sec_qa.index.store import ChunkStore
from sec_qa.retrieve.bm25 import BM25Index
from sec_qa.retrieve.parse_question import Filing
from sec_qa.retrieve.rerank import CrossEncoderScorer
from sec_qa.retrieve.search import Retriever


def load_chunks(data_dir: str) -> list[dict]:
    chunk_dir = (ROOT / data_dir).parent / "chunks"
    return [
        json.loads(line)
        for path in sorted(chunk_dir.glob("*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]


def load_catalog(data_dir: str) -> list[Filing]:
    """The indexed filings, read from the first chunk of each chunk file."""
    chunk_dir = (ROOT / data_dir).parent / "chunks"
    catalog = []
    for path in sorted(chunk_dir.glob("*.jsonl")):
        with path.open(encoding="utf-8") as lines:
            first = json.loads(next(lines))
        catalog.append(Filing(**{f.name: first[f.name] for f in fields(Filing)}))
    return catalog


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
