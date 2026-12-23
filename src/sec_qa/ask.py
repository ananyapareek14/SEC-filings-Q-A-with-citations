"""`python -m sec_qa.ask "What were Apple's iPhone net sales in fiscal 2025?"`

The company, fiscal year, form type and quarter are read from the question.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from sec_qa.config import ROOT, load_config
from sec_qa.llm.client import build_llm
from sec_qa.pipeline import answer_from_filings
from sec_qa.retrieve.build import build_retriever, load_catalog
from sec_qa.retrieve.parse_question import parse_question

DEFAULT_ASK_CONFIG = ROOT / "configs" / "hybrid_rerank.yaml"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question about the indexed filings.")
    parser.add_argument("question")
    parser.add_argument("--model", help="overrides llm.answer_model")
    parser.add_argument("--config", type=Path, default=DEFAULT_ASK_CONFIG)
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("sec_qa").setLevel(logging.INFO)

    cfg = load_config(args.config)
    catalog = load_catalog(cfg.ingest.data_dir)
    parsed = parse_question(args.question, cfg.company_aliases, catalog, cfg.retrieve.max_groups)
    if parsed.message:  # nothing to search, so no model or index is loaded
        print(parsed.message)
        return

    retriever = build_retriever(cfg)
    llm = build_llm(cfg.llm, args.model or cfg.llm.answer_model)
    started = time.time()
    answer = answer_from_filings(args.question, cfg, catalog, retriever, llm)
    print()
    for note in answer.notes:
        print(f"Note: {note}")
    print(f"{answer.text}\n")
    print(
        f"status={answer.status} attempts={answer.attempts} tokens_in={answer.input_tokens} "
        f"tokens_out={answer.output_tokens} seconds={time.time() - started:.1f}"
    )


if __name__ == "__main__":
    main()
