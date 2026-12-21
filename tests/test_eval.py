from __future__ import annotations

import pytest

from sec_qa.eval.metrics import first_hit_rank, is_gold_hit, is_holdout, recall_at_k
from sec_qa.eval.runner import select_questions
from sec_qa.retrieve.filters import filters_from_record

GOLD = [{"accession": "A-1", "section": "Item 7", "page": 24}]


def chunk(acc="A-1", section="Item 7", start=24, end=24) -> dict:
    return {"accession_number": acc, "section": section, "page_start": start, "page_end": end}


def test_hit_requires_accession_section_and_page_in_range() -> None:
    assert is_gold_hit(chunk(), GOLD[0])
    assert is_gold_hit(chunk(start=23, end=25), GOLD[0])  # chunk spanning a page break
    assert not is_gold_hit(chunk(acc="A-2"), GOLD[0])
    assert not is_gold_hit(chunk(section="Item 1A"), GOLD[0])
    assert not is_gold_hit(chunk(start=25, end=26), GOLD[0])


def test_first_hit_rank_is_one_based_and_none_when_absent() -> None:
    chunks = [chunk(acc="A-2"), chunk(section="Item 8"), chunk(), chunk()]
    assert first_hit_rank(chunks, GOLD) == 3
    assert first_hit_rank(chunks[:2], GOLD) is None


def test_recall_at_k_is_monotonic_and_counts_misses() -> None:
    ranks = [1, 3, 5, None]
    result = recall_at_k(ranks, [1, 3, 5, 10])
    assert result == {"recall@1": 0.25, "recall@3": 0.5, "recall@5": 0.75, "recall@10": 0.75}
    assert recall_at_k([], [1, 3]) == {"recall@1": 0.0, "recall@3": 0.0}


def test_holdout_split_is_stable_and_roughly_the_requested_size() -> None:
    ids = [f"q{n:03d}" for n in range(1000)]
    held = [i for i in ids if is_holdout(i, 0.2)]
    assert held == [i for i in ids if is_holdout(i, 0.2)]
    assert 150 < len(held) < 250


def test_splits_partition_the_questions() -> None:
    records = [{"id": f"q{n:03d}"} for n in range(100)]
    dev = select_questions(records, "dev", 0.2)
    held = select_questions(records, "heldout", 0.2)
    assert len(dev) + len(held) == 100
    assert not {r["id"] for r in dev} & {r["id"] for r in held}
    assert select_questions(records, "all", 0.2) == records


def test_filters_from_record() -> None:
    companies = {"Apple Inc.": "AAPL"}
    rec = {"company": "Apple Inc.", "fiscal_year": 2025, "form_type": "10-K"}
    assert filters_from_record(rec, companies) == {
        "ticker": "AAPL",
        "fiscal_year": 2025,
        "form_type": "10-K",
    }
    # several companies need one filter group each, which the question parser will provide
    assert filters_from_record({**rec, "company": ["Apple Inc.", "X"]}, companies) is None


def test_unknown_company_is_an_error_not_a_silent_unfiltered_search() -> None:
    rec = {"company": "Tesla", "fiscal_year": 2025, "form_type": "10-K"}
    with pytest.raises(KeyError):
        filters_from_record(rec, {"Apple Inc.": "AAPL"})
