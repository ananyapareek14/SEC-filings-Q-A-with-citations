"""Dense retrieval with hard metadata filters taken from an eval record (for now)."""

from __future__ import annotations

import logging
from typing import Any

from sec_qa.index.embedder import Embedder
from sec_qa.index.store import ChunkStore, Filters

log = logging.getLogger(__name__)


def filters_from_record(record: dict[str, Any], companies: dict[str, str]) -> Filters | None:
    """Filters for a single-company, single-year question; None if it needs several groups.

    The question parser that will do this from free text comes later. Until then the eval
    record's own fields stand in for it, so retrieval can be measured on its own.
    """
    company, year = record.get("company"), record.get("fiscal_year")
    if not isinstance(company, str) or not isinstance(year, int):
        return None
    return {"ticker": companies[company], "fiscal_year": year, "form_type": record["form_type"]}


def dense_search(
    question: str, filters: Filters, store: ChunkStore, embedder: Embedder, top_k: int
) -> list[dict[str, Any]]:
    hits = store.query(embedder.encode([question])[0], filters, top_k)
    log.info("filters=%s chunks=%d", filters, len(hits))
    return hits
