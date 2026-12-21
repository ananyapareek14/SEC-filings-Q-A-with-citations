"""Turn an HTML table into labelled rows, column headers and units."""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import Tag

from sec_qa.parse.blocks import clean, visible_text

NUMBER = re.compile(r"^(?:[($-]\s*)*(\d{1,3}(,\d{3})+|\d+)?(\.\d+)?(\s*[%)x])*(\s*pts?)?$")
DASH = re.compile(r"^\(?\$?\s*[—–-]+\s*\)?%?$")
YEAR = re.compile(r"^(19|20)\d\d$")
# Wording that marks a row as a column header rather than a group of figures.
HEADER_TEXT = re.compile(
    r"\bin (millions|thousands|billions)\b|\b(19|20)\d\d\b|\b(months?|years?|weeks?) end", re.I
)
UNITS = re.compile(
    r"\(((?:[^()]|\([^()]*\))*?\bin (?:millions|thousands|billions)\b(?:[^()]|\([^()]*\))*)\)"
    r"|\b((?:dollars |amounts )?in (?:millions|thousands|billions))\b",
    re.I,
)


@dataclass
class Cell:
    start: int
    end: int  # exclusive
    text: str

    def overlaps(self, start: int, end: int) -> bool:
        return self.start < end and start < self.end


def is_value(text: str) -> bool:
    if YEAR.match(text):
        return False
    return bool(DASH.match(text)) or (bool(NUMBER.match(text)) and any(c.isdigit() for c in text))


def find_units(*texts: str) -> str | None:
    """First units statement, e.g. 'In millions, except per share data'."""
    for text in texts:
        if match := UNITS.search(text):
            return clean(match.group(1) or match.group(2))
    return None


def read_rows(table: Tag) -> list[list[Cell]]:
    """Non-empty cells with their column positions, honouring colspan and rowspan."""
    rows: list[list[Cell]] = []
    occupied: dict[int, int] = {}  # column -> rows still covered by a rowspan
    for tr in table.find_all("tr"):
        cells: list[Cell] = []
        column = 0
        next_occupied = {c: n - 1 for c, n in occupied.items() if n > 1}
        for td in tr.find_all(["td", "th"], recursive=False):
            while column in occupied:
                column += 1
            width = int(td.get("colspan", 1) or 1)
            height = int(td.get("rowspan", 1) or 1)
            if height > 1:
                next_occupied.update({c: height - 1 for c in range(column, column + width)})
            if text := clean(visible_text(td)):
                cells.append(Cell(column, column + width, text))
            column += width
        occupied = next_occupied
        if cells:
            rows.append(_merge_symbols(cells))
    return rows


def _merge_symbols(cells: list[Cell]) -> list[Cell]:
    """Filings put '$', ')' and '%' in their own cells; rejoin them with the number."""
    merged: list[Cell] = []
    prefix: Cell | None = None
    for cell in cells:
        if cell.text in {"$", "(", "($", "$("}:
            prefix = cell
            continue
        if cell.text in {")", "%", ")%", "pts", "x"} and merged and is_value(merged[-1].text):
            merged[-1] = Cell(merged[-1].start, cell.end, merged[-1].text + cell.text)
            continue
        if prefix:
            symbol = prefix.text if prefix.text != "$" else "$ "
            cell = Cell(prefix.start, cell.end, symbol + cell.text)
            prefix = None
        merged.append(cell)
    return merged


def is_data_table(rows: list[list[Cell]]) -> bool:
    """Layout tables (bullets, headings) carry no figures beside their labels."""
    numeric = sum(1 for row in rows if any(is_value(c.text) for c in row[1:]))
    return len(rows) >= 2 and numeric >= 1


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _column_groups(body: list[list[Cell]]) -> list[tuple[int, int]]:
    """Value columns: defined by the figures, plus any text column that sits between them."""
    cells = [c for row in body for c in row if c.start > 0]
    groups = _merge_spans([(c.start, c.end) for c in cells if is_value(c.text)])
    if not groups:
        return []
    others = [
        (c.start, c.end)
        for row in body
        for c in row[1:]
        if c.start >= groups[0][0] and not any(c.overlaps(*g) for g in groups)
    ]
    return sorted(groups + _merge_spans(others))


def _is_section_label(row: list[Cell]) -> bool:
    """A lone left-column row that names a group of figures, such as 'Intelligent Cloud'."""
    if len(row) != 1 or row[0].start != 0:
        return False
    text = row[0].text
    return text.endswith(":") or not (text.endswith(",") or HEADER_TEXT.search(text))


def structure_table(rows: list[list[Cell]]) -> dict:
    """{'columns': [header per value column], 'rows': [{'label', 'values'}]}"""
    first = next(
        (i for i, row in enumerate(rows) if any(is_value(c.text) and c.start > 0 for c in row)),
        len(rows),
    )
    # Section labels such as "Net sales:" just above the first figures belong to the body.
    while first > 0 and _is_section_label(rows[first - 1]):
        first -= 1
    header, body = rows[:first], rows[first:]
    groups = _column_groups(body)
    if not groups:
        return {
            "columns": [],
            "rows": [{"label": " | ".join(c.text for c in r), "values": []} for r in rows],
        }

    columns = []
    for start, end in groups:
        parts = [c.text for row in header for c in row if c.start > 0 and c.overlaps(start, end)]
        columns.append(" ".join(parts))
    stub = " ".join(c.text for row in header for c in row if c.start == 0)

    out = []
    for row in body:
        label = " ".join(c.text for c in row if c.start < groups[0][0])
        values = [""] * len(groups)
        for cell in row:
            if cell.start < groups[0][0]:
                continue
            overlap = [max(0, min(cell.end, e) - max(cell.start, s)) for s, e in groups]
            best = max(range(len(groups)), key=overlap.__getitem__)
            values[best] = f"{values[best]} {cell.text}".strip()
        out.append({"label": label, "values": values})
    return {"stub": stub, "columns": columns, "rows": out}


def to_markdown(table: dict) -> str:
    def line(cells: list[str]) -> str:
        return "| " + " | ".join(c.replace("|", "/") for c in cells) + " |"

    if not table["columns"]:
        return "\n".join(row["label"] for row in table["rows"])
    head = [table.get("stub", "")] + table["columns"]
    lines = [line(head), line(["---"] * len(head))]
    lines += [line([row["label"]] + row["values"]) for row in table["rows"]]
    return "\n".join(lines)
