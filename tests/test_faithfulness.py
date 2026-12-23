import json

import pytest

pytest.importorskip("ragas")

from sec_qa.eval.faithfulness import score_answer, summarise  # noqa: E402
from sec_qa.llm.client import Reply  # noqa: E402


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        return Reply(json.dumps(self.replies.pop(0)), 100, 10)


def verdict(statement, value):
    return {"statement": statement, "reason": "r", "verdict": value}


def test_score_is_the_share_of_supported_statements():
    llm = FakeLLM(
        {"statements": ["Sales rose.", "Margins fell."]},
        {"statements": [verdict("Sales rose.", 1), verdict("Margins fell.", 0)]},
    )
    score, statements = score_answer("How were sales?", "Sales rose.", ["passage A"], llm)
    assert score == 0.5
    assert [s["verdict"] for s in statements] == [1, 0]
    assert "passage A" in llm.prompts[1]


def test_answer_with_no_statements_is_left_out_of_the_mean():
    score, statements = score_answer("Q?", "Hm.", ["passage"], FakeLLM({"statements": []}))
    assert score != score and statements == []
    metrics = summarise([{"faithfulness": None, "statements": []}], 1)
    assert metrics["answers_scored"] == 0 and metrics["faithfulness_mean"] is None
