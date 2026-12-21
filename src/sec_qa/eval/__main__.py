"""`python -m sec_qa.eval --config configs/baseline.yaml` runs the retrieval eval.

Defaults to the dev split. The held-out split is for final reporting only (--split heldout).
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from sec_qa.config import DEFAULT_CONFIG, ROOT, load_config
from sec_qa.eval.runner import format_summary, run_retrieval_eval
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieval evaluation (Recall@k).")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--label", default="baseline", help="short name for the results file")
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    cfg = load_config(args.config)
    mode = cfg.retrieve.mode
    store = ChunkStore(ROOT / cfg.index.index_dir, cfg.index.collection)
    embedder = SentenceTransformerEmbedder(cfg.index) if mode != "bm25" else None
    bm25 = None
    if mode != "dense":
        bm25 = BM25Index(load_chunks(cfg.ingest.data_dir), cfg.index.embed_heading_path)
    r = cfg.retrieve
    scorer = None
    if r.rerank_model:
        scorer = CrossEncoderScorer(
            r.rerank_model, r.rerank_max_length, r.rerank_batch_size, cfg.index.fp16
        )
    retriever = Retriever(r, store, embedder, bm25, scorer, cfg.index.embed_heading_path)
    print(format_summary(run_retrieval_eval(cfg, retriever, args.split, args.label)))


if __name__ == "__main__":
    main()
