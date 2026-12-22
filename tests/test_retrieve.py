from __future__ import annotations

from types import SimpleNamespace

import pytest

from sec_qa.config import RetrieveConfig
from sec_qa.retrieve.bm25 import BM25Index, matches, tokenize
from sec_qa.retrieve.rerank import rerank
from sec_qa.retrieve.search import Retriever, reciprocal_rank_fusion


def chunk(cid: str, text: str, ticker: str = "AAPL", year: int = 2025) -> dict:
    return {
        "chunk_id": cid, "ticker": ticker, "fiscal_year": year, "form_type": "10-K",
        "chunk_type": "text", "heading_path": "Item 1A", "text": text,
    }  # fmt: skip


RERANK_OFF = dict(rerank_model="", rerank_candidates=30, rerank_max_length=512, rerank_batch_size=8)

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
    base = dict(top_k=3, candidates=5, rrf_k=60, min_per_group=5, max_groups=6, **RERANK_OFF)
    with pytest.raises(ValueError):
        Retriever(RetrieveConfig(mode="nope", **base), None, None, None)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        Retriever(RetrieveConfig(mode="hybrid", **base), None, None, None)  # type: ignore[arg-type]


class FakeScorer:
    """Scores a passage by how many question words it contains."""

    def score(self, question: str, passages: list[str]) -> list[float]:
        words = set(question.lower().split())
        return [float(len(words & set(p.lower().split()))) for p in passages]


class FakeStore:
    def __init__(self, hits: list[dict]) -> None:
        self.hits, self.asked = hits, []

    def query(self, vector, filters, k):  # noqa: ANN001
        self.asked.append(k)
        return self.hits[:k]


class FakeEmbedder:
    def encode(self, texts):  # noqa: ANN001
        return [[0.0]] * len(texts)


def test_rerank_reorders_by_score_keeps_top_k_and_records_first_stage_rank() -> None:
    chunks = [chunk("a", "x"), chunk("b", "x"), chunk("c", "x")]
    out = rerank("tariffs hurt", chunks, ["none", "tariffs", "tariffs hurt"], FakeScorer(), 2)
    assert [c["chunk_id"] for c in out] == ["c", "b"]
    assert [c["first_stage_rank"] for c in out] == [3, 2]
    assert rerank("q", [], [], FakeScorer(), 5) == []
    with pytest.raises(ValueError):
        rerank("q", chunks, ["only one"], FakeScorer(), 2)


def test_retriever_fetches_a_wider_first_stage_then_reranks_to_top_k() -> None:
    hits = [chunk(str(n), "filler") for n in range(10)] + [chunk("hit", "tariffs hurt margins")]
    store = FakeStore(hits)
    cfg = RetrieveConfig(
        mode="dense", top_k=3, candidates=5, rrf_k=60, min_per_group=5, max_groups=6,
        rerank_model="fake", rerank_candidates=11, rerank_max_length=512, rerank_batch_size=8,
    )  # fmt: skip
    retriever = Retriever(cfg, store, FakeEmbedder(), None, FakeScorer(), True)  # type: ignore[arg-type]
    out = retriever.search("tariffs hurt", {})
    assert store.asked == [11]
    assert len(out) == 3 and out[0]["chunk_id"] == "hit"


def test_rerank_model_and_scorer_must_be_given_together() -> None:
    cfg = RetrieveConfig(
        mode="dense", top_k=3, candidates=5, rrf_k=60, min_per_group=5, max_groups=6,
        rerank_model="fake", rerank_candidates=11, rerank_max_length=512, rerank_batch_size=8,
    )  # fmt: skip
    with pytest.raises(ValueError):
        Retriever(cfg, FakeStore([]), FakeEmbedder(), None)  # type: ignore[arg-type]


def test_search_groups_gives_each_filing_its_share():
    class Grouped(Retriever):
        def __init__(self):
            self.cfg = SimpleNamespace(top_k=10, min_per_group=2)

        def search(self, question, filters):
            return [f"{filters['ticker']}{i}" for i in range(10)]

    hits = Grouped().search_groups("q", [{"ticker": "A"}, {"ticker": "B"}])
    assert hits == ["A0", "B0", "A1", "B1", "A2", "B2", "A3", "B3", "A4", "B4"]
