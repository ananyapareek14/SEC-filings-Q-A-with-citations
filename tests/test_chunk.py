"""Chunking rules. Tokens are counted as words here, so no tokenizer download is needed."""

from pathlib import Path

import pytest

from sec_qa.chunk.chunker import chunk_filing
from sec_qa.chunk.tables import split_rows
from sec_qa.config import ChunkConfig
from sec_qa.parse.filing import parse_filing

FIXTURES = Path(__file__).parent / "fixtures"


def count(text: str) -> int:
    return len(text.split())


def config(**changes) -> ChunkConfig:
    values = {
        "tokenizer": "unused",
        "max_tokens": 40,
        "overlap_tokens": 10,
        "min_tokens": 8,
        "caption_tokens": 10,
        "one_heading_sections": ["Item 1A"],
        "skip_sections": ["Signatures"],
    }
    return ChunkConfig(**values | changes)


def filing(*sections: tuple[str, list[dict]], printed=("1", "2", "3")) -> dict:
    meta = dict.fromkeys(
        "company ticker cik form_type fiscal_year fiscal_period period_end_date "
        "filing_date accession_number source_url".split(),
        "x",
    )
    return {
        "metadata": meta,
        "pages": [{"index": i, "printed": p} for i, p in enumerate(printed)],
        "sections": [{"section": n, "title": n, "blocks": b} for n, b in sections],
    }


def heading(text: str, page: int = 0, level: int = 1) -> dict:
    return {"type": "heading", "text": text, "page": page, "level": level}


def para(word: str, sentences: int = 1, page: int = 0) -> dict:
    text = " ".join(f"{word.title()} number {i} is here." for i in range(sentences))
    return {"type": "paragraph", "text": text, "page": page}


def chunks_of(*sections, **changes) -> list[dict]:
    return chunk_filing(filing(*sections), config(**changes), count)[0]


def test_no_chunk_crosses_an_item_boundary():
    chunks = chunks_of(("Item 1", [para("alpha")]), ("Item 2", [para("beta")]))
    assert [(c["section"], "Beta" in c["text"]) for c in chunks] == [
        ("Item 1", False),
        ("Item 2", True),
    ]


def test_long_text_is_split_between_sentences_with_overlap():
    chunks = chunks_of(("Item 7", [para("alpha", 20)]))
    assert len(chunks) > 2
    assert all(count(c["text"]) <= 40 and c["text"].endswith("here.") for c in chunks)
    for before, after in zip(chunks, chunks[1:], strict=False):
        assert after["text"].split(". ")[0] in before["text"]


def test_each_risk_factor_is_its_own_chunk_under_its_category():
    blocks = [
        heading("MARKET RISKS"),
        heading("Demand may fall.", level=2),
        para("alpha"),
        heading("Supply may fail.", level=2),
        para("beta"),
    ]
    first, second = chunks_of(("Item 1A", blocks))
    assert first["heading_path"] == "Item 1A > MARKET RISKS > Demand may fall."
    assert second["heading_path"] == "Item 1A > MARKET RISKS > Supply may fail."
    assert second["text"].startswith("Supply may fail.\n")


def test_a_category_styled_like_its_risks_stays_in_their_path():
    blocks = [heading("Market Risks"), heading("Demand may fall."), para("alpha")]
    blocks += [heading("Supply may fail."), para("beta")]
    blocks += [heading("Legal Risks"), heading("We may be sued."), para("gamma")]
    assert [c["heading_path"] for c in chunks_of(("Item 1A", blocks))] == [
        "Item 1A > Market Risks > Demand may fall.",
        "Item 1A > Market Risks > Supply may fail.",
        "Item 1A > Legal Risks > We may be sued.",
    ]


def test_table_chunks_stay_within_the_limit():
    block = {"type": "table", "text": "", "page": 0, "table": table(30) | {"caption": "word " * 99}}
    chunks = chunks_of(("Item 7", [block]), max_tokens=80)
    assert len(chunks) > 1 and all(count(c["text"]) <= 80 for c in chunks)


def test_small_groups_are_merged_and_no_heading_is_lost():
    blocks = [heading("One"), para("alpha"), heading("Two"), para("beta"), heading("Trailing")]
    (chunk,) = chunks_of(("Item 7", blocks))
    assert chunk["heading_path"] == "Item 7"
    assert chunk["text"].split("\n")[::2] == ["One", "Two", "Trailing"]


def test_pages_use_printed_numbers_and_fall_back_to_the_ordinal():
    section = ("Item 7", [para("alpha", page=1), para("beta", page=2)])
    (chunk,) = chunks_of(section)
    assert (chunk["page_start"], chunk["page_end"], chunk["page_is_printed"]) == (2, 3, True)
    (chunk,) = chunk_filing(filing(section, printed=(None, None, "3")), config(), count)[0]
    assert (chunk["page_start"], chunk["page_end"], chunk["page_is_printed"]) == (2, 3, False)


def table(rows: int) -> dict:
    return {
        "stub": "",
        "columns": ["2025", "2024"],
        "rows": [{"label": "Net sales:", "values": ["", ""]}]
        + [{"label": f"Product {i}", "values": ["$ 10", "$ 9"]} for i in range(rows)],
        "units": "in millions",
        "caption": "Sales by product",
    }


def test_large_tables_repeat_headers_and_group_labels():
    pieces = split_rows(table(12), 40, count)
    assert len(pieces) > 1
    assert all(p["columns"] == ["2025", "2024"] for p in pieces)
    assert all(p["rows"][0]["label"] == "Net sales:" for p in pieces)
    labels = [r["label"] for p in pieces for r in p["rows"] if r["values"][0]]
    assert labels == [f"Product {i}" for i in range(12)]


def test_table_chunks_carry_units_and_have_a_structured_copy():
    block = {"type": "table", "text": "", "page": 0, "table": table(2)}
    chunks, tables = chunk_filing(
        filing(("Item 7", [para("alpha"), block, para("beta")])), config(max_tokens=80), count
    )
    assert [c["chunk_type"] for c in chunks] == ["text", "table"]
    assert "Units: in millions" in chunks[1]["text"] and "| 2025 | 2024 |" in chunks[1]["text"]
    assert tables[chunks[1]["chunk_id"]]["units"] == "in millions"


@pytest.mark.parametrize(
    ("name", "form"),
    [
        ("aapl_10k_fy2025.htm", "10-K"),
        ("msft_10q_fy2025q1.htm", "10-Q"),
        ("nvda_10k_fy2025.htm", "10-K"),
    ],
)
def test_no_text_or_table_row_is_lost_on_real_excerpts(name, form):
    parsed = parse_filing((FIXTURES / name).read_text(encoding="utf-8"), form)
    meta = filing()["metadata"] | {"form_type": form}
    chunks, _ = chunk_filing({"metadata": meta, **parsed}, config(), count)
    everything = " ".join(" ".join(c["text"].split()) for c in chunks)
    for section in parsed["sections"]:
        if section["section"] == "Signatures":
            continue
        for block in section["blocks"]:
            lines = block["text"].split("\n") if block["type"] == "table" else []
            if block["type"] != "table":
                lines = block["text"].split(". ")
            for line in lines:
                assert " ".join(line.split()) in everything
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)
