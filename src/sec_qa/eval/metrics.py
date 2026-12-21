"""Retrieval metrics. Pure functions, no model or index needed."""

from __future__ import annotations

import hashlib
from typing import Any


def is_gold_hit(chunk: dict[str, Any], gold: dict[str, Any]) -> bool:
    """Match on accession + section + page range, not chunk text, so it survives re-chunking."""
    return (
        chunk["accession_number"] == gold["accession"]
        and chunk["section"] == gold["section"]
        and chunk["page_start"] <= gold["page"] <= chunk["page_end"]
    )


def first_hit_rank(chunks: list[dict[str, Any]], gold_chunks: list[dict[str, Any]]) -> int | None:
    """1-based rank of the first retrieved chunk that matches any gold passage."""
    for rank, chunk in enumerate(chunks, start=1):
        if any(is_gold_hit(chunk, g) for g in gold_chunks):
            return rank
    return None


def recall_at_k(ranks: list[int | None], ks: list[int]) -> dict[str, float]:
    """Share of questions whose first gold hit is within the top k."""
    if not ranks:
        return {f"recall@{k}": 0.0 for k in ks}
    return {f"recall@{k}": sum(r is not None and r <= k for r in ranks) / len(ranks) for k in ks}


def is_holdout(question_id: str, fraction: float) -> bool:
    """Stable split by hashing the id, so it never shifts when questions are added."""
    bucket = int(hashlib.sha256(question_id.encode()).hexdigest(), 16) % 1000
    return bucket < fraction * 1000
