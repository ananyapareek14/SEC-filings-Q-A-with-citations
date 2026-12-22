"""`python -m sec_qa.ask "question" --ticker AAPL --year 2025` answers from the filings.

The filters are flags for now; parsing them out of the question comes later.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from sec_qa.answer.generate import answer_question
from sec_qa.config import ROOT, load_config
from sec_qa.llm.client import GeminiClient
from sec_qa.retrieve.build import build_retriever

DEFAULT_ASK_CONFIG = ROOT / "configs" / "hybrid_rerank.yaml"


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask a question about the indexed filings.")
    parser.add_argument("question")
    parser.add_argument("--ticker", required=True)
    parser.add_argument("--year", type=int, required=True, help="fiscal year")
    parser.add_argument("--form", choices=["10-K", "10-Q"], default="10-K")
    parser.add_argument("--quarter", choices=["Q1", "Q2", "Q3"], help="with --form 10-Q")
    parser.add_argument("--model", help="overrides llm.answer_model")
    parser.add_argument("--config", type=Path, default=DEFAULT_ASK_CONFIG)
    args = parser.parse_args()
    if args.quarter and args.form != "10-Q":
        parser.error("--quarter needs --form 10-Q")

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("sec_qa").setLevel(logging.INFO)

    cfg = load_config(args.config)
    filters = {"ticker": args.ticker.upper(), "fiscal_year": args.year, "form_type": args.form}
    if args.quarter:
        filters["fiscal_period"] = args.quarter

    retriever = build_retriever(cfg)
    llm = GeminiClient(cfg.llm, args.model or cfg.llm.answer_model)
    started = time.time()
    chunks = retriever.search(args.question, filters)
    answer = answer_question(args.question, chunks, llm, cfg.answer.max_attempts)
    print(f"\n{answer.text}\n")
    print(
        f"status={answer.status} attempts={answer.attempts} tokens_in={answer.input_tokens} "
        f"tokens_out={answer.output_tokens} seconds={time.time() - started:.1f}"
    )


if __name__ == "__main__":
    main()
