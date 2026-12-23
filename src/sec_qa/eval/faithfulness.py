"""RAGAS faithfulness: the share of an answer's statements that the retrieved passages support.

RAGAS splits the answer into statements and judges them against every passage the answer model
was shown, cited or not. Its calls go through our client, so they are cached and rate limited.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import statistics
from pathlib import Path
from typing import Any

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")  # RAGAS sends usage data unless told not to

from ragas.llms.base import InstructorBaseRagasLLM
from ragas.metrics.collections import Faithfulness

from sec_qa.answer.prompt import passage
from sec_qa.config import Config
from sec_qa.eval.runner import git_state, write_result
from sec_qa.llm.client import LLM

log = logging.getLogger(__name__)

SYSTEM = "Reply with JSON that follows the schema."
MAX_ERRORS_IN_A_ROW = 3


class RagasLLM(InstructorBaseRagasLLM):
    """Our client behind the interface RAGAS expects. Keeps the last reply for inspection."""

    def __init__(self, llm: LLM) -> None:
        self.llm = llm
        self.last: Any = None

    def generate(self, prompt: str, response_model: type) -> Any:
        reply = self.llm.generate(SYSTEM, prompt, response_model.model_json_schema())
        self.last = response_model.model_validate_json(reply.text)
        return self.last

    async def agenerate(self, prompt: str, response_model: type) -> Any:
        return self.generate(prompt, response_model)


def score_answer(
    question: str, response: str, contexts: list[str], llm: LLM
) -> tuple[float, list[dict[str, Any]]]:
    """(score, one verdict per statement). The score is NaN when there are no statements."""
    adapter = RagasLLM(llm)
    metric = Faithfulness(llm=adapter)
    result = asyncio.run(
        metric.ascore(user_input=question, response=response, retrieved_contexts=contexts)
    )
    statements = getattr(adapter.last, "statements", [])
    # With no statements to judge, the last reply is the (empty) list of statements.
    return float(result.value), [s.model_dump() for s in statements if hasattr(s, "verdict")]


def summarise(rows: list[dict[str, Any]], total: int) -> dict[str, Any]:
    scores = [r["faithfulness"] for r in rows if r["faithfulness"] is not None]
    statements = [s for r in rows for s in r["statements"]]
    return {
        "answers": total,
        "answers_scored": len(scores),
        "faithfulness_mean": statistics.mean(scores) if scores else None,
        "answers_fully_faithful": sum(s == 1 for s in scores),
        "statements": len(statements),
        "statements_unsupported": sum(not s["verdict"] for s in statements),
    }


def run_faithfulness_eval(
    cfg: Config,
    answers_path: Path,
    questions: dict[str, str],
    chunks: dict[str, dict],
    llm: LLM,
    model: str,
) -> dict[str, Any]:
    answers = json.loads(answers_path.read_text(encoding="utf-8"))
    shown = [r for r in answers["per_question"] if r["status"] == "answered"]
    if any("retrieved_chunk_ids" not in r for r in shown):
        raise ValueError(f"{answers_path} has no retrieved passages; rerun the answer eval")
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    in_a_row = 0
    for record in shown:
        if in_a_row >= MAX_ERRORS_IN_A_ROW:
            errors.append(f"stopped after {in_a_row} failures in a row; rerun to resume")
            break
        response = " ".join(claim["text"] for claim in record["claims"])
        contexts = [
            passage(f"C{n}", chunks[i])
            for n, i in enumerate(record["retrieved_chunk_ids"], start=1)
        ]
        try:
            score, statements = score_answer(questions[record["id"]], response, contexts, llm)
        except Exception as error:  # noqa: BLE001 - one API failure must not lose the run
            in_a_row += 1
            errors.append(f"{record['id']}: {error}")
            log.warning("%s", errors[-1])
            continue
        in_a_row = 0
        value = None if score != score else score  # NaN is not valid JSON
        rows.append({"id": record["id"], "faithfulness": value, "statements": statements})
        print(f"  {record['id']} {value}", flush=True)
    result = {
        "answers_file": answers_path.name,
        "answer_model": answers["model"],
        "judge_model": model,
        "git": git_state(),
        "metrics": summarise(rows, len(shown)),
        "per_question": rows,
        "errors": errors,
    }
    label = f"faithfulness-{answers['label']}"
    result["path"] = write_result(cfg, result, answers["split"], label)
    return result
