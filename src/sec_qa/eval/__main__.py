"""`python -m sec_qa.eval --config configs/baseline.yaml` runs the retrieval eval.

`--answers` runs question -> answer instead, which calls Gemini.

Defaults to the dev split. The held-out split is for final reporting only (--split heldout).
"""

from __future__ import annotations

import argparse
import logging
from functools import partial
from pathlib import Path

from sec_qa.config import DEFAULT_CONFIG, load_config
from sec_qa.eval.answers import format_answer_summary, run_answer_eval
from sec_qa.eval.runner import format_summary, run_retrieval_eval
from sec_qa.llm.client import build_llm
from sec_qa.pipeline import answer_from_filings
from sec_qa.retrieve.build import build_retriever, load_catalog


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieval evaluation (Recall@k).")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--label", default="baseline", help="short name for the results file")
    parser.add_argument("--answers", action="store_true", help="evaluate generated answers")
    parser.add_argument("--model", help="with --answers: overrides llm.answer_model")
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    cfg = load_config(args.config)
    retriever = build_retriever(cfg)
    catalog = load_catalog(cfg.ingest.data_dir)
    if args.answers:
        model = args.model or cfg.llm.answer_model
        llm = build_llm(cfg.llm, model)
        ask = partial(answer_from_filings, cfg=cfg, catalog=catalog, retriever=retriever, llm=llm)
        result = run_answer_eval(cfg, ask, model, args.split, args.label)
        print(format_answer_summary(result))
        return
    print(format_summary(run_retrieval_eval(cfg, retriever, args.split, args.label, catalog)))


if __name__ == "__main__":
    main()
