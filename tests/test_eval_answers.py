from sec_qa.answer.generate import Answer
from sec_qa.eval.answers import gold_figures, score, summarise


def record(kind="revenue", gold="$209,586 million"):
    return {"id": "q", "type": kind, "gold_answer": gold}


def test_gold_figures_skip_dates_and_years():
    assert gold_figures("$359,241 million (September 27, 2025)") == {"359241"}
    assert gold_figures("Up 6.4% in fiscal 2025, from $13.64") == {"6.4", "13.64"}
    assert gold_figures("It creates supply risk.") == set()


def test_figures_are_looked_for_in_the_answer_not_its_citations():
    answered = Answer("answered", "Sales were $209,586 million. [1]\n\nCitations:\n1. [p. 23]")
    assert score(record(), answered)["missing_figures"] == []
    assert score(record(gold="$23 million"), answered)["missing_figures"] == ["23"]


def test_summary_separates_refusals_from_wrong_declines():
    def row(kind, status, **extra):
        base = {"type": kind, "status": status, "input_tokens": 10, "output_tokens": 2}
        return base | {"seconds": 1.0} | extra

    metrics = summarise(
        [
            row("revenue", "answered", gold_figures=["1"], missing_figures=[]),
            row("revenue", "needs_clarification", seconds=None),
            row("unanswerable", "not_in_filings"),
            row("unanswerable", "answered"),
            {"type": "risk", "status": "error"},
        ]
    )
    assert (metrics["answered"], metrics["wrongly_declined"]) == (0.5, 0.5)
    assert (metrics["refusal_accuracy"], metrics["errors"]) == (0.5, 1)
    assert metrics["all_gold_figures_present"] == 1.0
