"""Group prose under its headings, then pack each group into chunks of bounded size."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sec_qa.chunk.tokens import TokenCounter

SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z“\"(•])")


@dataclass
class Unit:
    """A paragraph, sentence or heading: the smallest piece that is kept together."""

    text: str
    page: int
    tokens: int
    block: int  # units of one block are rejoined with spaces, not newlines


@dataclass
class Group:
    path: list[str]
    units: list[Unit] = field(default_factory=list)
    has_body: bool = False  # False while the group holds only headings

    @property
    def tokens(self) -> int:
        return sum(u.tokens for u in self.units)


def split_text(text: str, limit: int, count: TokenCounter) -> list[str]:
    """Sentences; a sentence longer than the limit is cut between words."""
    pieces: list[str] = []
    for sentence in SENTENCE_END.split(text):
        if count(sentence) <= limit:
            pieces.append(sentence)
            continue
        words: list[str] = []
        size = 0
        for word in sentence.split():
            cost = count(word)
            if words and size + cost > limit:
                pieces.append(" ".join(words))
                words, size = [], 0
            words.append(word)
            size += cost
        pieces.append(" ".join(words))
    return pieces


def common_path(a: list[str], b: list[str]) -> list[str]:
    shared = []
    for left, right in zip(a, b, strict=False):
        if left != right:
            break
        shared.append(left)
    return shared


def _join(first: Group, second: Group) -> Group:
    return Group(
        common_path(first.path, second.path),
        first.units + second.units,
        first.has_body or second.has_body,
    )


def merge_small(groups: list[Group], min_tokens: int) -> list[Group]:
    """Fold groups below min_tokens into the next one (or the previous one, at the end).

    Groups with headings but no text of their own are always folded, so no heading is lost.
    """
    merged: list[Group] = []
    held: Group | None = None
    for group in groups:
        if held:
            group = _join(held, group)
            held = None
        if not group.has_body or group.tokens < min_tokens:
            held = group
        else:
            merged.append(group)
    if held:
        merged.append(_join(merged.pop(), held) if merged else held)
    return merged


def pack(units: list[Unit], max_tokens: int, overlap_tokens: int) -> list[list[Unit]]:
    """Greedy packing; each chunk after the first repeats the tail of the one before."""
    chunks: list[list[Unit]] = []
    current: list[Unit] = []
    size = 0
    for unit in units:
        if current and size + unit.tokens > max_tokens:
            chunks.append(current)
            tail: list[Unit] = []
            size = 0
            for previous in reversed(current):
                if size + previous.tokens > min(overlap_tokens, max_tokens - unit.tokens):
                    break
                tail.insert(0, previous)
                size += previous.tokens
            current = tail
        current.append(unit)
        size += unit.tokens
    if current:
        chunks.append(current)
    return chunks


def render(units: list[Unit]) -> str:
    text = ""
    for previous, unit in zip([None, *units], units, strict=False):
        if previous:
            text += " " if previous.block == unit.block else "\n"
        text += unit.text
    return text
