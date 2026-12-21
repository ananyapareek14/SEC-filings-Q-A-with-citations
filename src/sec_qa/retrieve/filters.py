"""Metadata filters for a question."""

from __future__ import annotations

from typing import Any

from sec_qa.index.store import Filters


def filters_from_record(record: dict[str, Any], companies: dict[str, str]) -> Filters | None:
    """Filters for a single-company, single-year question; None if it needs several groups.

    The question parser that will do this from free text comes later. Until then the eval
    record's own fields stand in for it, so retrieval can be measured on its own.
    """
    company, year = record.get("company"), record.get("fiscal_year")
    if not isinstance(company, str) or not isinstance(year, int):
        return None
    return {"ticker": companies[company], "fiscal_year": year, "form_type": record["form_type"]}
