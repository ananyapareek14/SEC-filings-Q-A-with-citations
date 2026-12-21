from __future__ import annotations

import pytest

from sec_qa.config import RetrieveConfig
from sec_qa.retrieve.bm25 import BM25Index, matches, tokenize
from sec_qa.retrieve.search import Retriever, reciprocal_rank_fusion


def chunk(cid: str, text: str, ticker: str = "AAPL", year: int = 2025) -> dict:
    return {
        "chunk_id": cid, "ticker": ticker, "fiscal_year": year, "form_type": "10-K",
        "chunk_type": "text", "heading_path": "Item 1A", "text": text,
    }  # fmt: skip


CHUNKS = [
    chunk("a", "tariffs on imported components could raise costs"),
    chunk("b", "the company repurchased shares of common stock"),
    chunk("c", "net sales were 209,586 million for the year"),
    chunk("d", "tariffs tariffs tariffs hurt margins", ticker="MSFT"),
    chunk("e", "tariffs in a different year", year=2024),
]
for _ in range(20):  # make the rare words rare relative to the corpus
    CHUNKS.append(chunk(f"filler{_}", "general discussion of the business", ticker="NVDA"))


def test_tokenize_keeps_numbers_whole_and_lowercases() -> None:
    assert tokenize("Net sales were $209,586 million; H20 up 4.5%") == [
        "net", "sales", "were", "209,586", "million", "h20", "up", "4.5",
    ]  # fmt: skip


def test_matches_supports_scalars_and_lists() -> None:
    c = chunk("a", "x")
    assert matches(c, {"ticker": "AAPL"})
    assert matches(c, {"ticker": ["AAPL", "MSFT"], "fiscal_year": 2025})
    assert not matches(c, {"ticker": "MSFT"})


def test_bm25_finds_the_exact_term_and_the_exact_figure() -> None:
    index = BM25Index(CHUNKS, with_heading_path=False)
    assert index.search("tariffs", {"ticker": "AAPL", "fiscal_year": 2025}, 3)[0]["chunk_id"] == "a"
    assert index.search("209,586", {}, 1)[0]["chunk_id"] == "c"


def test_bm25_filters_never_leak_and_unmatched_terms_return_nothing() -> None:
    index = BM25Index(CHUNKS, with_heading_path=False)
    hits = index.search("tariffs", {"ticker": "AAPL", "fiscal_year": 2025}, 10)
    assert [h["chunk_id"] for h in hits] == ["a"]
    assert index.search("zzzunknown", {}, 5) == []


def test_rrf_rewards_agreement_between_rankings() -> None:
    dense = [chunk("x", ""), chunk("y", ""), chunk("z", "")]
    keyword = [chunk("y", ""), chunk("w", ""), chunk("x", "")]
    fused = reciprocal_rank_fusion([dense, keyword], rrf_k=60, top_k=3)
    assert [c["chunk_id"] for c in fused][:2] == ["y", "x"]  # in both lists, so ranked first
    assert len(fused) == 3
    assert fused[0]["score"] == pytest.approx(1 / 62 + 1 / 61)


def test_retriever_validates_its_mode_and_dependencies() -> None:
    base = dict(top_k=3, candidates=5, rrf_k=60)
    with pytest.raises(ValueError):
        Retriever(RetrieveConfig(mode="nope", **base), None, None, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Retriever(RetrieveConfig(mode="hybrid", **base), None, None, None)  # type: ignore[arg-type]
