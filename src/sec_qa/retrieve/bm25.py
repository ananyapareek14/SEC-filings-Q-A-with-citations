"""Small BM25 keyword index over chunks, with the same hard filters as the vector store."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from sec_qa.index.store import Filters
from sec_qa.index.text import embedding_text

# Keeps numbers whole ("209,586", "4.5") and lowercases, so figures and names match exactly.
_TOKEN = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)*")


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def matches(chunk: dict[str, Any], filters: Filters) -> bool:
    for key, wanted in filters.items():
        allowed = wanted if isinstance(wanted, list | tuple | set) else [wanted]
        if chunk[key] not in allowed:
            return False
    return True


class BM25Index:
    def __init__(
        self,
        chunks: list[dict[str, Any]],
        with_heading_path: bool,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.term_counts = [Counter(tokenize(embedding_text(c, with_heading_path))) for c in chunks]
        self.lengths = [sum(tc.values()) for tc in self.term_counts]
        self.avg_len = sum(self.lengths) / len(chunks)
        doc_freq: Counter[str] = Counter()
        for tc in self.term_counts:
            doc_freq.update(tc.keys())
        n = len(chunks)
        # IDF is computed over the whole corpus, not just the filtered subset.
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in doc_freq.items()}

    def _score(self, i: int, query_terms: list[str]) -> float:
        tc, length = self.term_counts[i], self.lengths[i]
        norm = self.k1 * (1 - self.b + self.b * length / self.avg_len)
        return sum(
            self.idf[t] * tc[t] * (self.k1 + 1) / (tc[t] + norm) for t in query_terms if t in tc
        )

    def search(self, query: str, filters: Filters, k: int) -> list[dict[str, Any]]:
        terms = [t for t in dict.fromkeys(tokenize(query)) if t in self.idf]
        scored = [
            (self._score(i, terms), i) for i, c in enumerate(self.chunks) if matches(c, filters)
        ]
        scored = [(s, i) for s, i in scored if s > 0]
        scored.sort(key=lambda x: -x[0])
        return [{**self.chunks[i], "score": s} for s, i in scored[:k]]
