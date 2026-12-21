"""Assemble filing > section (Item) > heading / paragraph / table."""

from __future__ import annotations

import re

from sec_qa.parse.blocks import RawBlock, extract_blocks
from sec_qa.parse.pages import split_pages
from sec_qa.parse.tables import find_units, is_data_table, read_rows, structure_table, to_markdown

PART = re.compile(r"^part\s+(iv|i{1,3})\b", re.I)
ITEM = re.compile(r"^item\s*(\d{1,2}[a-c]?)\b\s*[.:\-–—]?\s*(.*)$", re.I)
SIGNATURES = re.compile(r"^signatures$", re.I)
# Some 10-Ks (NVIDIA) print the Item 8 statements under Item 15.
AUDIT_REPORT = re.compile(r"^report of independent registered public accounting firm", re.I)
EXHIBIT_INDEX = re.compile(r"^exhibit index$", re.I)
ITEM_8_TITLE = "Financial Statements and Supplementary Data"
MAX_HEADING = 400
CAPTION_LOOKBACK = 3


def _is_toc(block: RawBlock) -> bool:
    rows = block.table.find_all("tr")
    return sum(1 for r in rows if ITEM.match(r.get_text(" ", strip=True))) >= 3


def _caption(blocks: list[dict], page: int) -> list[str]:
    """Nearest preceding prose on this page or the one before, closest first."""
    found = []
    for block in reversed(blocks):
        if block["type"] == "table" or block["page"] < page - 1:
            break
        found.append(block["text"])
        if len(found) == CAPTION_LOOKBACK:
            break
    return found


def _previous_units(blocks: list[dict]) -> str | None:
    """Tables separated only by subheadings share the units stated above the first one."""
    for block in reversed(blocks):
        if block["type"] == "table":
            return block["table"]["units"]
        if block["type"] != "heading":
            break
    return None


def parse_filing(html: str, form_type: str) -> dict:
    """Return {'pages': [...], 'sections': [...]} for one 10-K or 10-Q."""
    printed, raw = split_pages(extract_blocks(html))
    # Parts are read before furniture removal, so running headers still count.
    sections: list[dict] = []
    current: dict | None = None
    part = ""
    block_id = 0

    def open_section(name: str, title: str) -> None:
        nonlocal current
        current = next((s for s in sections if s["section"] == name), None)
        if current is None:
            current = {"section": name, "title": title, "blocks": []}
            sections.append(current)

    open_section("Cover", "Cover")

    for block in raw:
        is_text = block.table is None
        short_heading = is_text and block.bold and len(block.text) <= MAX_HEADING

        if is_text and (match := PART.match(block.text)) and len(block.text) <= MAX_HEADING:
            part = match.group(1).upper()
            continue
        if short_heading and (match := ITEM.match(block.text)):
            item = f"Item {match.group(1).upper()}"
            name = f"Part {part}, {item}" if form_type == "10-Q" else item
            open_section(name, match.group(2).strip())
            continue
        if short_heading and SIGNATURES.match(block.text):
            open_section("Signatures", "Signatures")
            continue
        if form_type == "10-K" and is_text:
            if current["section"] == "Item 15" and block.bold and AUDIT_REPORT.match(block.text):
                open_section("Item 8", ITEM_8_TITLE)
            elif current["section"] == "Item 8" and EXHIBIT_INDEX.match(block.text):
                open_section("Item 15", "Exhibits and Financial Statement Schedules")

        entry: dict = {"page": block.page_index}
        if is_text:
            emphasised = block.bold or block.italic or block.text.isupper()
            heading = emphasised and len(block.text) <= MAX_HEADING
            entry |= {"type": "heading" if heading else "paragraph", "text": block.text}
            if heading:
                entry["level"] = 2 if block.italic else 1
        else:
            rows = read_rows(block.table)
            if not rows:
                continue
            if current["section"] == "Cover" and _is_toc(block):
                continue
            if is_data_table(rows):
                table = structure_table(rows)
                caption = _caption(current["blocks"], block.page_index)
                cells = (c.text for row in rows for c in row)
                table["units"] = find_units(*cells, *caption) or _previous_units(current["blocks"])
                table["caption"] = " / ".join(reversed(caption[:2]))
                entry |= {"type": "table", "text": to_markdown(table), "table": table}
            else:
                text = "\n".join(" ".join(c.text for c in row) for row in rows)
                entry |= {"type": "paragraph", "text": text}
        block_id += 1
        current["blocks"].append({"id": f"b{block_id:05d}", **entry})

    pages = [{"index": i, "printed": printed[i]} for i in sorted(printed)]
    return {"pages": pages, "sections": [s for s in sections if s["blocks"]]}
