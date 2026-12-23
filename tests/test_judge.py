import json
import random

from sec_qa.answer.models import Draft
from sec_qa.answer.render import claim_records
from sec_qa.eval.judge import (
    agreement,
    cases,
    controls,
    judge_all,
    judge_case,
    read_sheet,
    spot_check_sheet,
    summarise,
)
from sec_qa.llm.client import Reply


def chunk(chunk_id, accession):
    return {
        "chunk_id": chunk_id,
        "accession_number": accession,
        "company": "Apple Inc.",
        "form_type": "10-K",
        "fiscal_year": 2025,
        "fiscal_period": "FY",
        "period_end_date": "2025-09-27",
        "section": "Item 7",
        "section_title": "Item 7",
        "page_start": 23,
        "page_end": 23,
        "page_is_printed": True,
        "heading_path": "Item 7",
        "text": f"text of {chunk_id}",
    }


CHUNKS = {"a": chunk("a", "1"), "b": chunk("b", "2")}
CASE = {"question_id": "q1", "sentence": 1, "text": "Sales rose.", "chunk_ids": ["a", "b"]}


class Judge:
    def __init__(self, *verdicts):
        self.verdicts = verdicts

    def generate(self, system, prompt, schema):
        cited = [
            {"id": f"P{n}", "reason": "r", "verdict": v} for n, v in enumerate(self.verdicts, 1)
        ]
        return Reply(json.dumps({"citations": cited, "claim_supported": True}), 1, 1)


def test_claims_carry_calculation_inputs():
    draft = Draft.model_validate(
        {
            "answerable": True,
            "short_answer": [
                {
                    "text": "Sales changed.",
                    "citations": ["C1"],
                    "calculation": {
                        "operation": "difference",
                        "unit": "million",
                        "operands": [
                            {"value": "1", "citation": "C1"},
                            {"value": "3", "citation": "C2"},
                        ],
                    },
                }
            ],
            "details": [],
        }
    )
    (record,) = claim_records(draft, {"C1": CHUNKS["a"], "C2": CHUNKS["b"]})
    assert record["chunk_ids"] == ["a", "b"]
    assert record["text"].endswith("(computed: difference of 1, 3 = 2 million)")


def test_only_shown_answers_are_judged():
    claims = [{"text": "t", "chunk_ids": ["a"]}]
    rows = [
        {"id": "q1", "status": "answered", "claims": claims},
        {"id": "q2", "status": "unverified", "claims": []},
    ]
    assert [c["question_id"] for c in cases(rows)] == ["q1"]


def test_planted_citations_come_from_another_filing():
    real = [CASE | {"chunk_ids": ["a"]}, CASE | {"chunk_ids": ["b"]}]
    planted = controls(real, CHUNKS, 5, random.Random(0))
    assert sorted(c["chunk_ids"][0] for c in planted) == ["a", "b"]


def test_scores_and_human_agreement():
    judged = [judge_case(CASE, CHUNKS, Judge("supports", "no"))]
    metrics = summarise(judged, [judged[0] | {"verdicts": ["no"]}], total=1)
    assert (metrics["citations_supports"], metrics["citations_no"]) == (0.5, 0.5)
    assert metrics["planted_rejected"] == 1.0

    sheet = spot_check_sheet(judged, CHUNKS, 1.0, random.Random(0))
    assert read_sheet(sheet) == {}  # the judge's verdicts are not shown
    result = agreement(judged, read_sheet(sheet.replace("verdict: ", "verdict: partial")))
    assert (result["checked"], result["exact_agreement"]) == (2, 0.0)
    assert result["support_or_not_agreement"] == 0.5


class SkipsThenAnswers:
    def __init__(self):
        self.calls = 0

    def generate(self, system, prompt, schema):
        self.calls += 1
        judge = Judge("supports") if self.calls == 1 else Judge("supports", "partial")
        return judge.generate(system, prompt, schema)


def test_judge_is_asked_again_when_it_skips_a_passage():
    llm = SkipsThenAnswers()
    assert judge_case(CASE, CHUNKS, llm)["verdicts"] == ["supports", "partial"]
    assert llm.calls == 2


def test_skipped_passages_do_not_stop_the_run():
    done, errors = judge_all([CASE] * 4, CHUNKS, Judge("supports"))
    assert (done, len(errors)) == ([], 4)
