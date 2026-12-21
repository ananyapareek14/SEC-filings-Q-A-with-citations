"""Index tests use a fake embedder, so they need no model download or GPU."""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

from sec_qa.index.store import ChunkStore, build_where
from sec_qa.index.text import chunk_metadata, embedding_text

DIM = 16


class FakeEmbedder:
    """Same text -> same unit vector; different texts are (almost surely) different."""

    def encode(self, texts: list[str]) -> np.ndarray:
        rows = []
        for text in texts:
            seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:4], "big")
            vec = np.random.default_rng(seed).normal(size=DIM)
            rows.append(vec / np.linalg.norm(vec))
        return np.array(rows, dtype=np.float32)


def make_chunk(n: int, ticker: str, year: int, form: str = "10-K", text: str | None = None) -> dict:
    return {
        "chunk_id": f"{ticker}-{year}-{form}-{n}",
        "ticker": ticker,
        "fiscal_year": year,
        "form_type": form,
        "section": "Item 7",
        "heading_path": "Item 7 > Results",
        "page_start": 1,
        "page_end": 1,
        "page_is_printed": True,
        "chunk_type": "text",
        "text": text or f"{ticker} {year} {form} passage {n}",
    }


@pytest.fixture
def store(tmp_path):
    chunks = [
        make_chunk(n, ticker, year, form)
        for ticker in ("AAPL", "MSFT", "NVDA")
        for year in (2024, 2025)
        for form in ("10-K", "10-Q")
        for n in range(3)
    ]
    s = ChunkStore(tmp_path / "index", "test")
    s.rebuild(chunks, FakeEmbedder(), with_heading_path=True)
    return s


def test_embedding_text_adds_heading_path_to_prose_only() -> None:
    prose = make_chunk(1, "AAPL", 2025, text="body")
    table = {**prose, "chunk_type": "table", "text": "Table from Apple ...\n| a | b |"}
    assert embedding_text(prose, True) == "Item 7 > Results\n\nbody"
    assert embedding_text(prose, False) == "body"
    assert embedding_text(table, True) == table["text"]


def test_metadata_has_no_text_and_only_chroma_types() -> None:
    meta = chunk_metadata(make_chunk(1, "AAPL", 2025))
    assert "text" not in meta
    assert all(isinstance(v, str | int | float | bool) for v in meta.values())


def test_build_where() -> None:
    assert build_where({}) is None
    assert build_where({"ticker": "AAPL"}) == {"ticker": {"$eq": "AAPL"}}
    assert build_where({"ticker": "AAPL", "fiscal_year": [2025, 2024]}) == {
        "$and": [{"ticker": {"$eq": "AAPL"}}, {"fiscal_year": {"$in": [2024, 2025]}}]
    }


def test_rebuild_is_idempotent(store) -> None:
    before = store.count()
    chunks = [make_chunk(n, "AAPL", 2025) for n in range(2)]
    assert store.rebuild(chunks, FakeEmbedder(), with_heading_path=True) == 2
    assert before == 36 and store.count() == 2


def test_exact_text_is_its_own_nearest_neighbour(store) -> None:
    probe = "Item 7 > Results\n\nMSFT 2025 10-Q passage 1"
    hit = store.query(FakeEmbedder().encode([probe])[0], {}, k=1)[0]
    assert hit["chunk_id"] == "MSFT-2025-10-Q-1"
    assert hit["score"] == pytest.approx(1.0, abs=1e-3)


@pytest.mark.parametrize(
    "filters",
    [
        {"ticker": "AAPL"},
        {"ticker": "AAPL", "fiscal_year": 2025},
        {"ticker": "NVDA", "fiscal_year": 2024, "form_type": "10-K"},
        {"ticker": ["AAPL", "MSFT"], "fiscal_year": [2025]},
    ],
)
def test_filters_never_leak_other_companies_or_years(store, filters) -> None:
    query = FakeEmbedder().encode(["anything at all"])[0]
    hits = store.query(query, filters, k=36)
    assert hits, "filter should match something"
    for hit in hits:
        for key, wanted in filters.items():
            allowed = wanted if isinstance(wanted, list) else [wanted]
            assert hit[key] in allowed


def test_filter_matching_nothing_returns_nothing(store) -> None:
    query = FakeEmbedder().encode(["x"])[0]
    assert store.query(query, {"ticker": "TSLA"}, k=5) == []
