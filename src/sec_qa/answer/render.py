"""Lay out a validated draft: short answer, supporting detail, citation list."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sec_qa.answer.citations import format_citation
from sec_qa.answer.models import Calculation, Claim, Draft
from sec_qa.answer.validate import to_decimal

REFUSAL = "The filings provided don't contain the answer to this question."
UNVERIFIED = (
    "No answer is shown: the generated text could not be verified against the retrieved passages."
)


def compute(calc: Calculation) -> str:
    """The result, in the units of the inputs. Percentages and ratios show their rounding."""
    unit = "" if calc.unit == "none" else f" {calc.unit}"
    values = [to_decimal(o.value) for o in calc.operands]
    cents = Decimal("0.01")
    if calc.operation == "sum":
        return f"{sum(values):,}{unit}"
    if calc.operation == "difference":
        return f"{values[1] - values[0]:,}{unit}"
    if calc.operation == "ratio":
        return f"{(values[0] / values[1]).quantize(cents, ROUND_HALF_UP)} (2 decimals)"
    change = (values[1] - values[0]) / abs(values[0]) * 100
    return f"{change.quantize(cents, ROUND_HALF_UP)}% (2 decimals)"


def claim_records(draft: Draft, passages: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Each sentence as shown, with the chunks it cites (calculation inputs included)."""
    records = []
    for claim in [*draft.short_answer, *draft.details]:
        text, labels = claim.text, list(claim.citations)
        if calc := claim.calculation:
            inputs = ", ".join(o.value for o in calc.operands)
            name = calc.operation.replace("_", " ")
            text += f" (computed: {name} of {inputs} = {compute(calc)})"
            labels += [o.citation for o in calc.operands]
        ids = list(dict.fromkeys(passages[label]["chunk_id"] for label in labels))
        records.append({"text": text, "chunk_ids": ids})
    return records


def render(draft: Draft, passages: dict[str, dict[str, Any]]) -> tuple[str, list[str]]:
    """(answer text, chunk ids cited). Passages with the same citation share one number."""
    numbers: dict[str, int] = {}  # citation string -> marker
    chunk_ids: list[str] = []

    def mark(label: str) -> str:
        chunk = passages[label]
        if chunk["chunk_id"] not in chunk_ids:
            chunk_ids.append(chunk["chunk_id"])
        return f"[{numbers.setdefault(format_citation(chunk), len(numbers) + 1)}]"

    def sentence(claim: Claim) -> str:
        markers = "".join(dict.fromkeys(mark(c) for c in claim.citations))
        text = f"{claim.text} {markers}".strip()
        if calc := claim.calculation:
            inputs = ", ".join(f"{o.value} {mark(o.citation)}" for o in calc.operands)
            name = calc.operation.replace("_", " ")
            text += f"\n  Calculation: {name} of {inputs} = {compute(calc)}"
        return text

    parts = ["\n".join(sentence(c) for c in draft.short_answer)]
    if draft.details:
        parts.append("\n".join(f"- {sentence(c)}" for c in draft.details))
    parts.append("Citations:\n" + "\n".join(f"{n}. {text}" for text, n in numbers.items()))
    return "\n\n".join(parts), chunk_ids
