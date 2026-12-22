"""`python -m sec_qa.eval --config configs/baseline.yaml` runs the retrieval eval.

Defaults to the dev split. The held-out split is for final reporting only (--split heldout).
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from sec_qa.config import DEFAULT_CONFIG, load_config
from sec_qa.eval.runner import format_summary, run_retrieval_eval
from sec_qa.retrieve.build import build_retriever, load_catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieval evaluation (Recall@k).")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--label", default="baseline", help="short name for the results file")
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    cfg = load_config(args.config)
    retriever = build_retriever(cfg)
    catalog = load_catalog(cfg.ingest.data_dir)
    print(format_summary(run_retrieval_eval(cfg, retriever, args.split, args.label, catalog)))


if __name__ == "__main__":
    main()
