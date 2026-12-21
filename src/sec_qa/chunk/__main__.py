"""`python -m sec_qa.chunk --all` writes data/chunks/<accession>.jsonl and .tables.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sec_qa.chunk.chunker import chunk_filing
from sec_qa.chunk.tokens import TokenCounter, load_counter
from sec_qa.config import DEFAULT_CONFIG, ROOT, ChunkConfig, load_config


def chunk_one(path: Path, out_dir: Path, cfg: ChunkConfig, count: TokenCounter) -> str:
    parsed = json.loads(path.read_text(encoding="utf-8"))
    chunks, tables = chunk_filing(parsed, cfg, count)
    meta = parsed["metadata"]
    lines = "".join(json.dumps(c, ensure_ascii=False) + "\n" for c in chunks)
    (out_dir / f"{path.stem}.jsonl").write_text(lines, encoding="utf-8")
    (out_dir / f"{path.stem}.tables.json").write_text(
        json.dumps(tables, ensure_ascii=False), encoding="utf-8"
    )
    sizes = sorted(count(c["text"]) for c in chunks)
    return (
        f"{meta['ticker']:5} {meta['form_type']:5} FY{meta['fiscal_year']} {meta['fiscal_period']}"
        f"  chunks {len(chunks):4} (tables {len(tables):3})"
        f"  tokens median {sizes[len(sizes) // 2]:4} max {sizes[-1]:5}"
        f"  over limit {sum(s > cfg.max_tokens for s in sizes):2}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Split parsed filings into chunks.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--accession", nargs="+")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    args = parser.parse_args()

    config = load_config(args.config)
    data = (ROOT / config.ingest.data_dir).parent
    out_dir = data / "chunks"
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = (
        sorted((data / "parsed").glob("*.json"))
        if args.all
        else [data / "parsed" / f"{a}.json" for a in args.accession]
    )
    count = load_counter(config.chunk.tokenizer)
    for path in paths:
        print(chunk_one(path, out_dir, config.chunk, count))


if __name__ == "__main__":
    main()
