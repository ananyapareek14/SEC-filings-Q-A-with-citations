"""Render a structured table for embedding, splitting large ones between rows."""

from __future__ import annotations

from sec_qa.chunk.tokens import TokenCounter
from sec_qa.parse.tables import to_markdown


def split_rows(table: dict, max_tokens: int, count: TokenCounter) -> list[dict]:
    """Pieces of at most max_tokens (header included). Each keeps the column headers.

    A group label such as 'Net sales:' is repeated when its rows continue into the next piece.
    """

    def size(rows: list[dict]) -> int:
        return count(to_markdown({**table, "rows": rows}))

    pieces: list[list[dict]] = []
    current: list[dict] = []
    label: dict | None = None
    for row in table["rows"]:
        is_label = bool(table["columns"]) and not any(row["values"])
        if current and size(current + [row]) > max_tokens:
            # A label left at the bottom moves on with the rows it names.
            if label is not None and current[-1] is label:
                current.pop()
            if current:
                pieces.append(current)
            current = [label] if label is not None and not is_label else []
        current.append(row)
        if is_label:
            label = row
    if current:
        pieces.append(current)
    return [{**table, "rows": rows} for rows in pieces]


def trim_caption(caption: str, max_tokens: int, count: TokenCounter) -> str:
    """The end of the caption, which is nearest the table. The full prose has its own chunk."""
    words = caption.split()
    while words and count(" ".join(words)) > max_tokens:
        words = words[max(1, len(words) // 10) :]
    return " ".join(words)


def table_text(table: dict, description: str) -> str:
    lines = [description]
    if table["units"]:
        lines.append(f"Units: {table['units']}")
    if table["caption"]:
        lines.append(f"Context: {table['caption']}")
    return "\n".join([*lines, to_markdown(table)])
