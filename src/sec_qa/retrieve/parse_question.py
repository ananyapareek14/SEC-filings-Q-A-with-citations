"""Read company, fiscal year, form type and quarter from a question. Pure functions.

Nothing is guessed: a question without a company or a year gets a request to add it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from itertools import product

from sec_qa.index.store import Filters

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = re.compile(rf"\b({MONTHS})\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", re.IGNORECASE)
YEAR = r"(?:(?:fiscal(?:\s+year)?|FY)\s*)?(20\d{2})"
YEAR_RANGE = re.compile(rf"\b{YEAR}\s*(?:-|–|to|through)\s*{YEAR}\b", re.IGNORECASE)
SINGLE_YEAR = re.compile(r"(?<![\w$,.])(?:FY\s*)?(20\d{2})(?![\w]|[,.]\d)", re.IGNORECASE)
SHORT_YEAR = re.compile(r"\bFY\s*'?(\d{2})\b", re.IGNORECASE)
QUARTERS = {
    "Q1": r"\bQ1\b|\b1Q\b|\b(?:first|1st)[\s-]+(?:fiscal\s+)?quarter\b",
    "Q2": r"\bQ2\b|\b2Q\b|\b(?:second|2nd)[\s-]+(?:fiscal\s+)?quarter\b|\bsix months\b",
    "Q3": r"\bQ3\b|\b3Q\b|\b(?:third|3rd)[\s-]+(?:fiscal\s+)?quarter\b|\bnine months\b",
}
FOURTH_QUARTER = r"\bQ4\b|\b4Q\b|\b(?:fourth|4th)[\s-]+(?:fiscal\s+)?quarter\b"
ANNUAL = r"\b10-?K\b|\bannual report\b"
QUARTERLY = r"\b10-?Q\b|\bquarterly report\b"


@dataclass(frozen=True)
class Filing:
    ticker: str
    form_type: str
    fiscal_year: int
    fiscal_period: str  # FY | Q1 | Q2 | Q3
    period_end_date: str  # YYYY-MM-DD


@dataclass
class ParsedQuestion:
    groups: list[Filters] = field(default_factory=list)  # one search per group
    message: str | None = None  # why nothing can be searched
    notes: list[str] = field(default_factory=list)  # limits to tell the user about


def _found(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def find_companies(question: str, aliases: dict[str, list[str]]) -> list[str]:
    """Tickers in the order they are mentioned. Tickers match only in capitals."""
    positions = {}
    for ticker, names in aliases.items():
        hits = [re.search(rf"\b{ticker}\b", question)]
        hits += [re.search(rf"\b{re.escape(n)}\b", question, re.IGNORECASE) for n in names]
        if starts := [h.start() for h in hits if h]:
            positions[ticker] = min(starts)
    return sorted(positions, key=positions.get)


def find_years(question: str) -> list[int]:
    years = {int(y) for y in SINGLE_YEAR.findall(question)}
    years |= {2000 + int(y) for y in SHORT_YEAR.findall(question)}
    for first, last in YEAR_RANGE.findall(question):
        years |= set(range(int(first), int(last) + 1))
    return sorted(years)


def _dated_filings(
    question: str, tickers: list[str], catalog: list[Filing]
) -> tuple[list[Filing], str]:
    """Filings whose period ends on a date in the question, and the question without them."""
    matched: list[Filing] = []
    for match in DATE.finditer(question):
        month, day, year = match.groups()
        iso = datetime.strptime(f"{month} {day} {year}", "%B %d %Y").date().isoformat()
        hits = [f for f in catalog if f.ticker in tickers and f.period_end_date == iso]
        if hits:
            matched += hits
            question = question.replace(match.group(), " ")
    return matched, question


def _group(ticker: str, form: str, year: int, quarter: str | None) -> Filters:
    group = {"ticker": ticker, "fiscal_year": year, "form_type": form}
    if quarter:
        group["fiscal_period"] = quarter
    return group


def parse_question(
    question: str, aliases: dict[str, list[str]], catalog: list[Filing], max_groups: int
) -> ParsedQuestion:
    covered = ", ".join(names[0] for names in aliases.values())
    tickers = find_companies(question, aliases)
    if not tickers:
        return ParsedQuestion(message=f"Which company? The filings cover {covered}.")

    dated, rest = _dated_filings(question, tickers, catalog)
    years = find_years(rest)
    quarters = [q for q, pattern in QUARTERS.items() if _found(pattern, question)]
    if not years and not dated:
        return ParsedQuestion(
            message="Which fiscal year? Add it to the question, e.g. 'fiscal 2025'."
        )

    result = ParsedQuestion()
    if _found(FOURTH_QUARTER, question):
        result.notes.append("There is no 10-Q for a fourth quarter; the 10-K is searched instead.")
    form = "10-Q" if quarters or _found(QUARTERLY, question) else "10-K"
    if quarters and _found(ANNUAL, question):
        form = "10-K"
        quarters = []

    wanted = [_group(t, form, y, q) for t, y, q in product(tickers, years, quarters or [None])]
    wanted += [
        _group(
            f.ticker,
            f.form_type,
            f.fiscal_year,
            None if f.fiscal_period == "FY" else f.fiscal_period,
        )
        for f in dated
    ]
    for group in wanted:
        exists = any(all(getattr(f, k) == v for k, v in group.items()) for f in catalog)
        if not exists:
            label = " ".join(
                str(group[k]) for k in ("ticker", "form_type", "fiscal_period") if k in group
            )
            result.notes.append(f"No {label} filing for fiscal {group['fiscal_year']} is indexed.")
        elif group not in result.groups:
            result.groups.append(group)

    if not result.groups:
        result.message = "The filings provided don't cover that period. " + " ".join(result.notes)
    elif len(result.groups) > max_groups:
        result.message = (
            f"That needs {len(result.groups)} filings (limit {max_groups}). "
            "Ask about fewer companies, years or quarters."
        )
        result.groups = []
    return result
