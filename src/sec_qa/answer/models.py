"""The structure the model must reply in."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Operand(BaseModel):
    value: str = Field(description="A figure exactly as written in the passage, e.g. 209,586")
    citation: str = Field(description="ID of the passage that states the figure, e.g. C2")


class Calculation(BaseModel):
    operation: Literal["difference", "percent_change", "sum", "ratio"]
    unit: Literal["thousand", "million", "billion", "none"] = Field(
        description="Scale of the input figures as the passages state it, e.g. million"
    )
    operands: list[Operand] = Field(
        description="difference and percent_change: [earlier or first, later or second]. "
        "ratio: [numerator, denominator]."
    )


class Claim(BaseModel):
    text: str = Field(description="One sentence, without citation markers")
    citations: list[str] = Field(description="IDs of the passages that support the sentence")
    calculation: Calculation | None = None


class Draft(BaseModel):
    answerable: bool = Field(description="False if the passages do not contain the answer")
    short_answer: list[Claim]
    details: list[Claim]
