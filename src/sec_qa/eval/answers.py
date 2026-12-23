"""Run the whole pipeline over the labelled set and score what needs no LLM judge."""

from __future__ import annotations

import dataclasses
import json
import logging
import re
import statistics
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

from sec_qa.answer.generate import Answer
from sec_qa.answer.validate import figures, numbers
from sec_qa.config import ROOT, Config
from sec_qa.eval.runner import git_state, select_questions, write_result
from sec_qa.retrieve.parse_question import DATE

log = logging.getLogger(__name__)

DECLINED = ("not_in_filings", "needs_clarification")  # both show no answer
MAX_ERRORS_IN_A_ROW = 3  # a quota or outage will not clear within the run


def gold_figures(gold_answer: str) -> set[str]:
    """Amounts and percentages in a gold answer; dates, years and names are left out."""
    text = DATE.sub(" ", gold_answer)
    wanted = {value for value, unit, dollars in figures(text) if unit or dollars}
    wanted |= {m.replace(",", "") for m in re.findall(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", text)}
    wanted |= {m for m in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)}
    return wanted


def answer_body(text: str) -> str:
    """The answer without its citation list, whose page numbers are not claims."""
    return text.split("\nCitations:")[0]


def score(record: dict[str, Any], answer: Answer) -> dict[str, Any]:
    row: dict[str, Any] = {"id": record["id"], "type": record["type"], "status": answer.status}
    if record["type"] != "unanswerable":
        wanted = gold_figures(record["gold_answer"])
        if wanted:
            found = numbers(answer_body(answer.text)) if answer.status == "answered" else set()
            row["gold_figures"] = sorted(wanted)
            row["missing_figures"] = sorted(wanted - found)
    return row


def summarise(rows: list[dict[str, Any]]) -> dict[str, Any]:
    def share(subset: list[dict], test: Callable[[dict], bool]) -> float | None:
        return sum(map(test, subset)) / len(subset) if subset else None

    ran = [r for r in rows if r["status"] != "error"]
    answerable = [r for r in ran if r["type"] != "unanswerable"]
    unanswerable = [r for r in ran if r["type"] == "unanswerable"]
    with_figures = [r for r in answerable if "gold_figures" in r]
    seconds = [r["seconds"] for r in ran if r.get("seconds") is not None]
    return {
        "errors": len(rows) - len(ran),
        # which model wrote the final reply; more than one key means the run is mixed
        "answered_by": dict(Counter(r["models"][-1] for r in ran if r.get("models"))),
        "n_answerable": len(answerable),
        "answered": share(answerable, lambda r: r["status"] == "answered"),
        "wrongly_declined": share(answerable, lambda r: r["status"] in DECLINED),
        "unverified": share(answerable, lambda r: r["status"] == "unverified"),
        "n_unanswerable": len(unanswerable),
        "refusal_accuracy": share(unanswerable, lambda r: r["status"] in DECLINED),
        "n_with_figures": len(with_figures),
        "all_gold_figures_present": share(with_figures, lambda r: not r["missing_figures"]),
        "seconds_median": statistics.median(seconds) if seconds else None,
        "seconds_max": max(seconds, default=None),
        "input_tokens_mean": statistics.mean(r["input_tokens"] for r in ran) if ran else None,
        "output_tokens_mean": statistics.mean(r["output_tokens"] for r in ran) if ran else None,
    }


def run_answer_eval(
    cfg: Config, ask: Callable[[str], Answer], model: str, split: str, label: str
) -> dict[str, Any]:
    """`ask` is the whole pipeline for one question."""
    records = [
        json.loads(line)
        for line in (ROOT / cfg.eval.questions).read_text(encoding="utf-8").splitlines()
    ]
    rows: list[dict[str, Any]] = []
    failures = 0
    for record in select_questions(records, split, cfg.eval.holdout_fraction):
        if failures >= MAX_ERRORS_IN_A_ROW:
            log.warning("stopping after %d failures in a row; rerun to resume", failures)
            break
        started = time.time()
        try:
            answer = ask(record["question"])
        except Exception as error:  # noqa: BLE001 - one API failure must not lose the run
            failures += 1
            log.warning("%s failed: %s", record["id"], error)
            rows.append(
                {"id": record["id"], "type": record["type"], "status": "error", "error": str(error)}
            )
            continue
        failures = 0
        row = score(record, answer)
        # Model time comes from the calls themselves, so cached replies and the client-side
        # rate limit do not distort it.
        timed = answer.model_seconds is not None
        row["seconds"] = answer.retrieval_seconds + answer.model_seconds if timed else None
        row |= {
            "attempts": answer.attempts,
            "models": answer.models,
            "input_tokens": answer.input_tokens,
            "output_tokens": answer.output_tokens,
            "elapsed": time.time() - started,
            "errors": answer.errors,
            "cited_chunk_ids": answer.cited_chunk_ids,
            "retrieved_chunk_ids": answer.retrieved_chunk_ids,
            "answer": answer.text,
            "claims": answer.claims,
        }
        rows.append(row)
        print(f"  {record['id']} {answer.status}", flush=True)
    result = {
        "label": label,
        "split": split,
        "model": model,
        "git": git_state(),
        "config": dataclasses.asdict(cfg),
        "metrics": summarise(rows),
        "per_question": rows,
    }
    result["path"] = write_result(cfg, result, split, f"answers-{label}")
    return result


def format_answer_summary(result: dict[str, Any]) -> str:
    lines = [f"split={result['split']}  model={result['model']}"]
    for name, value in result["metrics"].items():
        shown = f"{value:.2f}" if isinstance(value, float) else value
        lines.append(f"  {name:25} {shown}")
    lines.append(f"written to {result['path']}")
    return "\n".join(lines)
