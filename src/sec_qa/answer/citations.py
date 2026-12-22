"""Turn a retrieved chunk's metadata into a human-readable citation."""

from __future__ import annotations

from string import capwords
from typing import Any

SHORT_TITLES = {"management": "MD&A"}


def section_label(chunk: dict[str, Any]) -> str:
    section, title = chunk["section"], chunk["section_title"]
    if title == section:
        return section
    for start, short in SHORT_TITLES.items():
        if title.lower().startswith(start):
            return f"{section}. {short}"
    return f"{section}. {capwords(title) if title.isupper() else title}"


def period_label(chunk: dict[str, Any]) -> str:
    quarter = "" if chunk["fiscal_period"] == "FY" else f"{chunk['fiscal_period']} "
    return f"{chunk['form_type']} {quarter}FY{chunk['fiscal_year']}"


def page_label(chunk: dict[str, Any]) -> str:
    start, end = chunk["page_start"], chunk["page_end"]
    pages = f"p. {start}" if start == end else f"pp. {start}-{end}"
    return pages if chunk["page_is_printed"] else f"{pages} (page order; no printed number)"


def format_citation(chunk: dict[str, Any]) -> str:
    parts = [chunk["company"], period_label(chunk), section_label(chunk), page_label(chunk)]
    return f"[{', '.join(parts)}]"
