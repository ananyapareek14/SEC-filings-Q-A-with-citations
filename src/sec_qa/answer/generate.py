"""Generate an answer from retrieved chunks, or decline."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from pydantic import ValidationError

from sec_qa.answer.models import Draft
from sec_qa.answer.prompt import SYSTEM, build_prompt, label_passages
from sec_qa.answer.render import REFUSAL, UNVERIFIED, claim_records, render
from sec_qa.answer.validate import order_operands, validate
from sec_qa.llm.client import LLM

log = logging.getLogger(__name__)


@dataclass
class Answer:
    status: str  # answered | not_in_filings | unverified
    text: str
    cited_chunk_ids: list[str] = field(default_factory=list)
    retrieved_chunk_ids: list[str] = field(default_factory=list)  # all shown to the model
    claims: list[dict[str, Any]] = field(default_factory=list)  # sentence and its chunks
    attempts: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    errors: list[str] = field(default_factory=list)  # validation problems, over all attempts
    notes: list[str] = field(default_factory=list)  # limits of the search, shown to the user
    retrieval_seconds: float = 0.0
    models: list[str] = field(default_factory=list)  # model behind each attempt
    model_seconds: float | None = 0.0  # None when a reply's duration was not recorded


def answer_question(
    question: str, chunks: list[dict[str, Any]], llm: LLM, max_attempts: int
) -> Answer:
    if not chunks:
        return Answer("not_in_filings", REFUSAL)
    passages = label_passages(chunks)
    base = build_prompt(question, passages)
    result = Answer("unverified", UNVERIFIED)
    result.retrieved_chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    prompt = base
    for attempt in range(1, max_attempts + 1):
        reply = llm.generate(SYSTEM, prompt, Draft.model_json_schema())
        result.attempts = attempt
        result.models.append(reply.model)
        result.input_tokens += reply.input_tokens
        result.output_tokens += reply.output_tokens
        if reply.seconds is None or result.model_seconds is None:
            result.model_seconds = None
        else:
            result.model_seconds += reply.seconds
        try:
            draft = Draft.model_validate_json(reply.text)
        except ValidationError:
            problems = ["the reply was not valid JSON in the required format"]
        else:
            order_operands(draft, passages)
            problems = validate(draft, passages)
            if not problems:
                if not draft.answerable:
                    result.status, result.text = "not_in_filings", REFUSAL
                else:
                    result.status = "answered"
                    result.text, result.cited_chunk_ids = render(draft, passages)
                    result.claims = claim_records(draft, passages)
                return result
        log.warning("attempt %d rejected: %s", attempt, "; ".join(problems))
        result.errors += problems
        prompt = (
            f"{base}\n\nYour previous reply was rejected. Fix these problems:\n- "
            + "\n- ".join(problems)
        )
    return result
