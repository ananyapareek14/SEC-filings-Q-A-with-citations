"""Question in, cited answer out: parse, retrieve, generate. Used by `ask` and by the eval."""

from __future__ import annotations

import time

from sec_qa.answer.generate import Answer, answer_question
from sec_qa.config import Config
from sec_qa.llm.client import LLM
from sec_qa.retrieve.parse_question import Filing, parse_question
from sec_qa.retrieve.search import Retriever


def answer_from_filings(
    question: str, cfg: Config, catalog: list[Filing], retriever: Retriever, llm: LLM
) -> Answer:
    parsed = parse_question(question, cfg.company_aliases, catalog, cfg.retrieve.max_groups)
    if parsed.message:
        return Answer("needs_clarification", parsed.message, model_seconds=None)
    started = time.time()
    chunks = retriever.search_groups(question, parsed.groups)
    retrieval_seconds = time.time() - started
    answer = answer_question(question, chunks, llm, cfg.answer.max_attempts)
    answer.notes, answer.retrieval_seconds = parsed.notes, retrieval_seconds
    return answer
