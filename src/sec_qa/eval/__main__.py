"""`python -m sec_qa.eval --config configs/baseline.yaml` runs the retrieval eval.

`--answers` runs question -> answer instead, which calls Gemini.
`--judge ANSWERS.json` scores the citations in such a run with the judge model.
`--faithfulness ANSWERS.json` scores the answers in such a run with RAGAS.
`--agreement JUDGE.json` compares the judge with a filled-in spot-check sheet.

Defaults to the dev split. The held-out split is for final reporting only (--split heldout).
"""

from __future__ import annotations

import argparse
import json
import logging
from functools import partial
from pathlib import Path

from sec_qa.config import DEFAULT_CONFIG, ROOT, load_config
from sec_qa.eval.answers import format_answer_summary, run_answer_eval
from sec_qa.eval.judge import agreement, read_sheet, run_judge_eval
from sec_qa.eval.runner import format_summary, run_retrieval_eval
from sec_qa.llm.client import GeminiClient, build_llm
from sec_qa.pipeline import answer_from_filings
from sec_qa.retrieve.build import build_retriever, load_catalog, load_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description="Retrieval evaluation (Recall@k).")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--split", choices=["dev", "heldout", "all"], default="dev")
    parser.add_argument("--label", default="baseline", help="short name for the results file")
    parser.add_argument("--answers", action="store_true", help="evaluate generated answers")
    parser.add_argument("--model", help="overrides the answer or judge model")
    parser.add_argument("--judge", type=Path, help="answer results file to judge")
    parser.add_argument("--faithfulness", type=Path, help="answer results file to score")
    parser.add_argument("--agreement", type=Path, help="judge results file with a filled-in sheet")
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    cfg = load_config(args.config)
    if args.agreement:
        judged = json.loads(args.agreement.read_text(encoding="utf-8"))["judged"]
        sheet = args.agreement.with_suffix(".spotcheck.md").read_text(encoding="utf-8")
        print(json.dumps(agreement(judged, read_sheet(sheet)), indent=2))
        return
    if args.faithfulness:
        # Imported here because RAGAS is an optional, heavy dependency.
        from sec_qa.eval.faithfulness import run_faithfulness_eval

        model = args.model or cfg.llm.judge_model
        chunks = {c["chunk_id"]: c for c in load_chunks(cfg.ingest.data_dir)}
        lines = (ROOT / cfg.eval.questions).read_text(encoding="utf-8").splitlines()
        questions = {r["id"]: r["question"] for r in map(json.loads, lines)}
        llm = GeminiClient(cfg.llm, model)
        result = run_faithfulness_eval(cfg, args.faithfulness, questions, chunks, llm, model)
        for name, value in result["metrics"].items():
            shown = f"{value:.2f}" if isinstance(value, float) else value
            print(f"  {name:24} {shown}")
        print(f"errors: {len(result['errors'])}")
        print(f"written to {result['path']}")
        return
    if args.judge:
        model = args.model or cfg.llm.judge_model
        chunks = {c["chunk_id"]: c for c in load_chunks(cfg.ingest.data_dir)}
        # No fallback: it would let the answer model grade its own citations.
        llm = GeminiClient(cfg.llm, model)
        result = run_judge_eval(cfg, args.judge, chunks, llm, model)
        for name, value in result["metrics"].items():
            shown = f"{value:.2f}" if isinstance(value, float) else value
            print(f"  {name:20} {shown}")
        print(f"errors: {len(result['errors'])}")
        print(f"written to {result['path']}")
        print(f"spot-check sheet: {result.get('sheet', 'not written: the run is incomplete')}")
        return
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
