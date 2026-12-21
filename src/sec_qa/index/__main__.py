"""`python -m sec_qa.index --rebuild` embeds data/chunks/*.jsonl into the Chroma index."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from sec_qa.config import DEFAULT_CONFIG, ROOT, load_config
from sec_qa.index.embedder import SentenceTransformerEmbedder
from sec_qa.index.store import ChunkStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Embed chunks and build the vector index.")
    parser.add_argument("--rebuild", action="store_true", required=True)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()

    cfg = load_config(args.config)
    chunk_dir = (ROOT / cfg.ingest.data_dir).parent / "chunks"
    chunks = [
        json.loads(line)
        for path in sorted(chunk_dir.glob("*.jsonl"))
        for line in path.read_text(encoding="utf-8").splitlines()
    ]
    print(f"{len(chunks)} chunks from {chunk_dir}")

    started = time.time()
    embedder = SentenceTransformerEmbedder(cfg.index)
    loaded = time.time() - started
    print(f"model {cfg.index.embedding_model} on {embedder.device}, loaded in {loaded:.0f}s")

    store = ChunkStore(ROOT / cfg.index.index_dir, cfg.index.collection)
    started = time.time()
    total = store.rebuild(
        chunks,
        embedder,
        cfg.index.embed_heading_path,
        on_batch=lambda done, n: print(f"  embedded {done}/{n}", flush=True),
    )
    print(f"indexed {total} chunks in {time.time() - started:.0f}s -> {ROOT / cfg.index.index_dir}")


if __name__ == "__main__":
    main()
