import json

import pytest

from sec_qa.answer.citations import format_citation
from sec_qa.answer.generate import answer_question
from sec_qa.answer.models import Draft
from sec_qa.answer.prompt import label_passages
from sec_qa.answer.render import REFUSAL, UNVERIFIED
from sec_qa.answer.validate import numbers, validate
from sec_qa.llm.client import Reply


def chunk(n=1, text="Net sales (in millions)\n| iPhone | $ 209,586 | $ 201,183 |", page=23):
    return {
        "chunk_id": f"acc-{n}", "company": "Apple Inc.", "form_type": "10-K",
        "fiscal_year": 2025, "fiscal_period": "FY", "period_end_date": "2025-09-27",
        "section": "Item 7", "section_title": "Management's Discussion and Analysis",
        "heading_path": "Item 7 > Sales", "page_start": page, "page_end": page,
        "page_is_printed": True, "text": text,
    }  # fmt: skip


def claim(text, citations=("C1",), calculation=None):
    return {"text": text, "citations": list(citations), "calculation": calculation}


def draft(*claims, answerable=True):
    return {"answerable": answerable, "short_answer": list(claims), "details": []}


def check(*claims):
    return validate(Draft.model_validate(draft(*claims)), label_passages([chunk()]))


class FakeLLM:
    def __init__(self, *replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        return Reply(json.dumps(self.replies.pop(0)), 100, 10)


def calc(operation, *pairs, unit="million"):
    operands = [{"value": v, "citation": c} for v, c in pairs]
    return {"operation": operation, "unit": unit, "operands": operands}


def test_numbers_skip_names():
    text = "Item 1A of the 10-K says H20 sales in Q1 were $4,500 million, up 12.5%."
    assert numbers(text) == {"4500", "12.5"}


def test_numbers_skip_names_written_with_unicode_hyphens():
    assert numbers("the 10\u2011K and a 10\u2011for\u20111 split, Q\u20101") == set()


def test_supported_claim_passes():
    assert check(claim("iPhone net sales were $209,586 million in fiscal 2025.")) == []


def test_quoted_figures_need_the_unit_the_passage_states():
    assert "in billions" in check(claim("iPhone net sales were $209,586 billion."))[0]
    assert "missing its unit" in check(claim("iPhone net sales were $209,586."))[0]
    prose = chunk(text="Operating income increased $19.1 billion. Diluted EPS was $13.64.")
    passages = label_passages([prose])
    good = draft(claim("It rose $19.1 billion, with EPS of $13.64."))
    assert validate(Draft.model_validate(good), passages) == []
    bad = draft(claim("It rose $19.1 million."))
    assert "in millions" in validate(Draft.model_validate(bad), passages)[0]


def test_missing_unknown_and_unsupported_are_rejected():
    assert "no citation" in check(claim("Sales grew.", citations=()))[0]
    assert "unknown citation C9" in check(claim("Sales grew.", citations=("C9",)))[0]
    # Rounding a figure makes it one the passage does not state.
    assert "209.6" in check(claim("iPhone net sales were $209.6 billion."))[0]


def test_calculation_inputs_must_be_in_the_cited_passage():
    bad = calc("difference", ("201,183", "C1"), ("999", "C1"))
    assert "'999'" in check(claim("The change in iPhone sales.", calculation=bad))[0]


def test_calculated_amount_carries_a_unit_the_passage_states():
    pairs = ("201,183", "C1"), ("209,586", "C1")
    difference = claim("The change in iPhone sales.", calculation=calc("difference", *pairs))
    llm = FakeLLM(draft(difference))
    assert "= 8,403 million" in answer_question("Change?", [chunk()], llm, 1).text
    wrong = calc("difference", *pairs, unit="billion")
    assert "unit billion" in check(claim("The change.", calculation=wrong))[0]


def test_answer_is_rendered_with_citations_and_computed_result():
    growth = calc("percent_change", ("201,183", "C1"), ("209,586", "C1"))
    llm = FakeLLM(draft(claim("iPhone net sales grew in fiscal 2025.", calculation=growth)))
    answer = answer_question("How fast?", [chunk()], llm, max_attempts=2)
    assert answer.status == "answered"
    assert "= 4.18% (2 decimals)" in answer.text
    assert "1. [Apple Inc., 10-K FY2025, Item 7. MD&A, p. 23]" in answer.text
    assert answer.cited_chunk_ids == ["acc-1"]


def test_bad_draft_is_regenerated_then_declined():
    wrong = draft(claim("Sales were $1 million.", citations=()))
    llm = FakeLLM(wrong, wrong)
    answer = answer_question("Sales?", [chunk()], llm, max_attempts=2)
    assert (answer.status, answer.text, answer.attempts) == ("unverified", UNVERIFIED, 2)
    assert "rejected" in llm.prompts[1]
    assert answer.input_tokens == 200


def test_declines_when_model_or_retrieval_finds_nothing():
    llm = FakeLLM(draft(answerable=False))
    assert answer_question("Azure?", [chunk()], llm, max_attempts=2).text == REFUSAL
    assert answer_question("Azure?", [], FakeLLM(), max_attempts=2).status == "not_in_filings"


def test_quarterly_citation():
    quarterly = {**chunk(), "form_type": "10-Q", "fiscal_period": "Q1", "page_end": 24}
    assert format_citation(quarterly) == "[Apple Inc., 10-Q Q1 FY2025, Item 7. MD&A, pp. 23-24]"


@pytest.mark.parametrize(
    ("operation", "result"), [("difference", "= 12,989 million"), ("percent_change", "= 13.51%")]
)
def test_reversed_calculation_inputs_are_put_in_year_order(operation, result):
    table = "Net sales (in millions)\n|  | 2025 | 2024 |\n| --- | --- | --- |\n"
    services = chunk(text=table + "| Services | 109,158 | 96,169 |")
    for values in (("96,169", "109,158"), ("109,158", "96,169")):
        pairs = [(v, "C1") for v in values]
        sentence = claim("Services changed.", calculation=calc(operation, *pairs))
        answer = answer_question("Change?", [services], FakeLLM(draft(sentence)), max_attempts=1)
        assert result in answer.text
        assert answer.retrieved_chunk_ids == ["acc-1"]


@pytest.mark.parametrize(
    "sentence",
    [
        "The filing reports 2,494 shares.",
        "Diluted weighted\u2011average shares of 2,494 were used.",
        "There were 2,494 diluted weighted-average shares.",
        "Diluted shares increased from 2,494 to 24,940.",
    ],
)
def test_share_counts_need_the_scale_of_their_table(sentence):
    table = "(In millions, except per share data)\n| Diluted shares | 24,940 | 2,494 |"
    passages = label_passages([chunk(text=table)])
    errors = validate(Draft.model_validate(draft(claim(sentence))), passages)
    assert "share count 2494 is missing its unit" in " ".join(errors)
    scaled = sentence.replace("2,494", "2,494 million").replace("24,940", "24,940 million")
    assert validate(Draft.model_validate(draft(claim(scaled))), passages) == []


def test_share_counts_written_out_in_the_passage_need_no_scale():
    text = "As of June 30, 115,000 shares were held by the trustee."
    passages = label_passages([chunk(text=text)])
    sentence = claim("The trustee held 115,000 shares.")
    assert validate(Draft.model_validate(draft(sentence)), passages) == []
