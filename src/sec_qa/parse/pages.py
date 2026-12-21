"""Printed page numbers, and removal of running headers and footers."""

from __future__ import annotations

import re
from itertools import groupby

from sec_qa.parse.blocks import RawBlock

# "12", or "Apple Inc. | 2025 Form 10-K | 12"
FOOTER = re.compile(r"^(?:.*\bForm 10-[KQ]\s*\|\s*)?(\d{1,3})$")
RUNNING_HEADER = re.compile(
    r"^(table of contents|part\s+[iv]+(\s*,\s*[iv]+)*|item\s+\d+[a-c]?(\s*,\s*\d+[a-c]?)*"
    r"|nvidia corporation and subsidiaries|\(continued\))$",
    re.I,
)
CONTINUED = re.compile(r"^notes to .*financial statements(\s*\(continued\))?$", re.I)
HEADER_DEPTH = 3


def split_pages(blocks: list[RawBlock]) -> tuple[dict[int, str | None], list[RawBlock]]:
    """Return {page_index: printed number} and the blocks with page furniture removed."""
    printed: dict[int, str | None] = {}
    kept: list[RawBlock] = []
    notes_titles: set[str] = set()
    for index, group in groupby(blocks, key=lambda b: b.page_index):
        page = list(group)
        printed[index] = None
        if page[-1].table is None and (match := FOOTER.match(page[-1].text)):
            printed[index] = match.group(1)
            page.pop()
        for position, block in enumerate(page):
            if block.table is None and position < HEADER_DEPTH:
                if RUNNING_HEADER.match(block.text):
                    continue
                if CONTINUED.match(block.text):
                    title = re.sub(r"\s*\(continued\)", "", block.text, flags=re.I).lower()
                    if title in notes_titles:
                        continue
                    notes_titles.add(title)
            kept.append(block)
    return printed, kept
