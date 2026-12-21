"""Fiscal year and period from filing metadata (never from the filing date)."""

from __future__ import annotations

import re
from datetime import date, timedelta

# 52/53-week calendars can end a period a few days into the next month.
DRIFT = timedelta(days=7)


def fiscal_period(form: str, report_date: date, fiscal_year_end: str) -> tuple[int, str]:
    """Map a period end date to (fiscal_year, FY|Q1|Q2|Q3).

    `fiscal_year_end` is the submissions API's MMDD string. The fiscal year is named
    after the calendar year in which it ends.
    """
    end = date(2001, int(fiscal_year_end[:2]), int(fiscal_year_end[2:])) - DRIFT
    period = report_date - DRIFT
    if form == "10-K":
        return period.year, "FY"
    months_in = (period.month - end.month) % 12
    quarter = round(months_in / 3)
    if quarter not in (1, 2, 3):
        raise ValueError(
            f"{report_date} is not a quarter end for fiscal year end {fiscal_year_end}"
        )
    return period.year + (period.month > end.month), f"Q{quarter}"


def dei_value(html: str, name: str) -> str | None:
    """Visible text of an inline XBRL `dei:` fact such as DocumentFiscalYearFocus."""
    match = re.search(
        rf'<ix:nonNumeric\b[^>]*\bname="dei:{name}"[^>]*>(.*?)</ix:nonNumeric>', html, re.S
    )
    if not match:
        return None
    return re.sub(r"<[^>]+>", "", match.group(1)).strip() or None
