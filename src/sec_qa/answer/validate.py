"""Check a draft against the passages the model was shown. Pure functions."""

from __future__ import annotations

import logging
import re
from decimal import Decimal
from typing import Any

from sec_qa.answer.models import Calculation, Claim, Draft
from sec_qa.answer.prompt import passage

log = logging.getLogger(__name__)

# A free-standing number. Skips names such as 10-K, Item 1A, Q1, H20.
# Models also write those names with the Unicode hyphens U+2010 and U+2011.
HYPHEN = "[-\u2010\u2011]"
NUMBER = re.compile(
    rf"(?<![\w.,])(?<!\w{HYPHEN})\d+(?:,\d{{3}})*(?:\.\d+)?(?!\w|{HYPHEN}[A-Za-z]|,\d)"
)


# The scale word written straight after a number, as in "$19.1 billion".
SCALE = re.compile(r"\s*(thousand|million|billion)s?\b", re.IGNORECASE)


def numbers(text: str) -> set[str]:
    return {match.replace(",", "") for match in NUMBER.findall(text)}


def figures(text: str) -> list[tuple[str, str | None, bool]]:
    """(value, scale word after it or None, whether a dollar sign precedes it) for each number."""
    found = []
    for match in NUMBER.finditer(text):
        scale = SCALE.match(text, match.end())
        dollars = text[: match.start()].rstrip(" (").endswith("$")
        unit = scale.group(1).lower() if scale else None
        found.append((match.group().replace(",", ""), unit, dollars))
    return found


def declares(text: str, unit: str) -> bool:
    """Whether a passage states a scale for its tables, e.g. "(in millions)"."""
    return re.search(rf"\bin\s+{unit}s\b", text, re.IGNORECASE) is not None


def states_unit(text: str, value: str, unit: str) -> bool:
    """The passage writes `value unit`, or lists `value` bare under an "in <unit>s" heading."""
    written = {scale for found, scale, _ in figures(text) if found == value}
    return unit in written or (None in written and declares(text, unit))


# A share count has "shares" closely after it, or leading up to it as in "shares of 2,494".
SHARES_AFTER = re.compile(rf"\s+(?:(?:[\w,]|{HYPHEN})+\s+){{0,3}}?shares\b", re.IGNORECASE)
SHARES_BEFORE = re.compile(
    r"\bshares\b[^.;$]{0,60}?(?:\b(?:of|was|were|to|from|at|totall?ed)|:)\s+$", re.IGNORECASE
)
FULL_COUNT = 1_000_000  # a number this large is already written out, not scaled


def unscaled_share_counts(text: str) -> list[str]:
    """Share counts written without thousand, million or billion."""
    found = []
    for match in NUMBER.finditer(text):
        value, before = match.group(), text[: match.start()]
        if YEAR.fullmatch(value) or before.rstrip(" (").endswith("$"):
            continue
        if SCALE.match(text, match.end()) or text[match.end() :].lstrip().startswith("%"):
            continue
        if Decimal(value.replace(",", "")) >= FULL_COUNT:
            continue
        if SHARES_AFTER.match(text, match.end()) or SHARES_BEFORE.search(before):
            found.append(value.replace(",", ""))
    return found


def _check_share_units(claim_text: str, sources: list[str], where: str) -> list[str]:
    errors = []
    for value in unscaled_share_counts(claim_text):
        for source in (s for s in sources if value in numbers(s)):
            written = any(found == value and unit for found, unit, _ in figures(source))
            if written or any(declares(source, s) for s in ("thousand", "million", "billion")):
                errors.append(
                    f"{where}: share count {value} is missing its unit (thousand/million/billion)"
                )
                break
    return errors


def _check_units(claim_text: str, sources: list[str], where: str) -> list[str]:
    errors = []
    for value, unit, dollars in figures(claim_text):
        holding = [s for s in sources if value in numbers(s)]
        if not holding:
            continue  # reported as an unsupported figure
        if unit:
            if not any(states_unit(s, value, unit) for s in holding):
                errors.append(f"{where}: the cited passages do not give {value} in {unit}s")
        # Dollar amounts of a thousand or more are never per-share, so a table's scale applies.
        elif dollars and Decimal(value) >= 1000:
            scales = ("thousand", "million", "billion")
            if any(declares(s, scale) for s in holding for scale in scales):
                errors.append(f"{where}: {value} is missing its unit (thousand/million/billion)")
    return errors


YEAR = re.compile(r"\b20\d{2}\b")
ORDERED = ("difference", "percent_change")  # both take [earlier, later]


def column_year(text: str, value: str) -> int | None:
    """The one year heading the table columns that hold `value`, if there is exactly one."""
    years: set[str] = set()
    header: list[str] = []
    previous: list[str] = []
    for line in text.splitlines():
        if not line.startswith("|"):
            header, previous = [], []
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if all(cell == "---" for cell in cells):
            header = previous
        for heading, cell in zip(header, cells, strict=False):
            if numbers(cell) == {value}:
                years.update(YEAR.findall(heading))
        previous = cells
    return int(years.pop()) if len(years) == 1 else None


def _check_calculation(
    calc: Calculation, seen: dict[str, set[str]], shown: dict[str, str], where: str
) -> list[str]:
    errors = []
    needed = len(calc.operands) >= 2 if calc.operation == "sum" else len(calc.operands) == 2
    if not needed:
        errors.append(f"{where}: wrong number of operands for {calc.operation}")
    for operand in calc.operands:
        values = numbers(operand.value)
        if operand.citation not in seen:
            errors.append(f"{where}: unknown citation {operand.citation}")
        elif len(values) != 1 or not values <= seen[operand.citation]:
            errors.append(f"{where}: {operand.value!r} is not a figure in {operand.citation}")
        elif calc.unit != "none" and not states_unit(shown[operand.citation], *values, calc.unit):
            errors.append(f"{where}: {operand.citation} does not state the unit {calc.unit}")
    if not errors and calc.operation in ("percent_change", "ratio"):
        divisor = calc.operands[0 if calc.operation == "percent_change" else 1]
        if to_decimal(divisor.value) == 0:
            errors.append(f"{where}: cannot divide by zero")
    return errors


def to_decimal(value: str) -> Decimal:
    (number,) = numbers(value)
    result = Decimal(number)
    # Filings write negative amounts in parentheses or with a minus sign.
    return -result if value.strip().startswith(("(", "-", "$(", "$ (")) else result


def validate(draft: Draft, passages: dict[str, dict[str, Any]]) -> list[str]:
    """Every problem found; an empty list means the draft can be shown."""
    if not draft.answerable:
        return []
    if not draft.short_answer:
        return ["answerable is true but short_answer is empty"]
    shown = {label: passage(label, chunk) for label, chunk in passages.items()}
    seen = {label: numbers(text) for label, text in shown.items()}
    errors: list[str] = []
    claims: list[Claim] = [*draft.short_answer, *draft.details]
    for number, claim in enumerate(claims, start=1):
        where = f"sentence {number}"
        cited = list(claim.citations)
        if claim.calculation:
            errors += _check_calculation(claim.calculation, seen, shown, where)
            cited += [o.citation for o in claim.calculation.operands]
        if not claim.citations and not claim.calculation:
            errors.append(f"{where}: no citation")
        errors += [f"{where}: unknown citation {c}" for c in claim.citations if c not in seen]
        supported = set().union(*(seen.get(c, set()) for c in cited))
        for value in sorted(numbers(claim.text) - supported):
            errors.append(
                f"{where}: figure {value} is not in the cited passages (if you computed it, "
                "take it out of the sentence and fill in `calculation` instead)"
            )
        sources = [shown[c] for c in cited if c in shown]
        errors += _check_units(claim.text, sources, where)
        errors += _check_share_units(claim.text, sources, where)
    return errors


def order_operands(draft: Draft, passages: dict[str, dict[str, Any]]) -> None:
    """Put reversed difference and percent_change inputs in [earlier, later] order, in place.

    Reversed inputs flip the sign of the result. Only tables with dated columns say which is which.
    """
    for claim in [*draft.short_answer, *draft.details]:
        calc = claim.calculation
        if not calc or calc.operation not in ORDERED or len(calc.operands) != 2:
            continue
        years = []
        for operand in calc.operands:
            chunk, values = passages.get(operand.citation), numbers(operand.value)
            known = chunk is not None and len(values) == 1
            years.append(column_year(chunk["text"], *values) if known else None)
        if None not in years and years[0] > years[1]:
            log.info("reordering %s inputs to run from %s to %s", calc.operation, *years[::-1])
            calc.operands.reverse()
