"""Check a draft against the passages the model was shown. Pure functions."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

from sec_qa.answer.models import Calculation, Claim, Draft
from sec_qa.answer.prompt import passage

# A free-standing number. Skips names such as 10-K, Item 1A, Q1, H20.
NUMBER = re.compile(r"(?<![\w.,])(?<!\w-)\d+(?:,\d{3})*(?:\.\d+)?(?!\w|-[A-Za-z]|,\d)")


def numbers(text: str) -> set[str]:
    return {match.replace(",", "") for match in NUMBER.findall(text)}


def _check_calculation(
    calc: Calculation, seen: dict[str, set[str]], texts: dict[str, str], where: str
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
        elif calc.unit != "none" and calc.unit not in texts[operand.citation]:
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
    texts = {label: text.lower() for label, text in shown.items()}
    errors: list[str] = []
    claims: list[Claim] = [*draft.short_answer, *draft.details]
    for number, claim in enumerate(claims, start=1):
        where = f"sentence {number}"
        cited = list(claim.citations)
        if claim.calculation:
            errors += _check_calculation(claim.calculation, seen, texts, where)
            cited += [o.citation for o in claim.calculation.operands]
        if not claim.citations and not claim.calculation:
            errors.append(f"{where}: no citation")
        errors += [f"{where}: unknown citation {c}" for c in claim.citations if c not in seen]
        supported = set().union(*(seen.get(c, set()) for c in cited))
        for value in sorted(numbers(claim.text) - supported):
            errors.append(f"{where}: figure {value} is not in the cited passages")
    return errors
