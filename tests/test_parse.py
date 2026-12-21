"""Parser behaviour on excerpts of real filings (see the comment at the top of each fixture)."""

from pathlib import Path

import pytest

from sec_qa.parse.filing import parse_filing

FIXTURES = Path(__file__).parent / "fixtures"


def parse(name: str, form: str) -> tuple[dict, dict]:
    result = parse_filing((FIXTURES / name).read_text(encoding="utf-8"), form)
    return result, {s["section"]: s for s in result["sections"]}


def texts(section: dict) -> list[str]:
    return [b["text"] for b in section["blocks"]]


def table(section: dict, needle: str) -> dict:
    return next(
        b["table"] for b in section["blocks"] if b["type"] == "table" and needle in b["text"]
    )


def row(parsed: dict, label: str) -> list[str]:
    return next(r["values"] for r in parsed["rows"] if r["label"].startswith(label))


@pytest.fixture(scope="module")
def apple():
    return parse("aapl_10k_fy2025.htm", "10-K")


@pytest.fixture(scope="module")
def microsoft():
    return parse("msft_10q_fy2025q1.htm", "10-Q")


@pytest.fixture(scope="module")
def nvidia():
    return parse("nvda_10k_fy2025.htm", "10-K")


def test_items_come_from_the_body_not_the_table_of_contents(apple):
    result, sections = apple
    assert list(sections) == ["Cover", "Item 1", "Item 7"]
    assert sections["Item 1"]["title"] == "Business"
    assert texts(sections["Item 1"])[0] == "Company Background"


def test_printed_page_numbers_are_read_and_footers_removed(apple):
    result, _ = apple
    assert [p["printed"] for p in result["pages"]] == [None, "1", "21", "23"]
    assert not any("Form 10-K |" in t for s in result["sections"] for t in texts(s))


def test_table_keeps_year_headers_units_and_symbols(apple):
    sales = table(apple[1]["Item 7"], "iPhone")
    assert sales["units"] == "dollars in millions"
    assert sales["columns"] == ["2025", "Change", "2024", "Change", "2023"]
    assert row(sales, "iPhone") == ["$ 209,586", "4%", "$ 201,183", "—%", "$ 200,583"]
    assert row(sales, "Total net sales")[0] == "$ 416,161"


def test_running_headers_do_not_start_sections_or_appear_as_text(microsoft):
    _, sections = microsoft
    assert list(sections) == ["Cover", "Part I, Item 1"]
    body = texts(sections["Part I, Item 1"])
    assert "PART I" not in body and "Item 1" not in body


def test_words_split_across_tags_stay_whole(microsoft):
    all_text = " ".join(t for s in microsoft[0]["sections"] for t in texts(s))
    assert "FINANCI AL" not in all_text


def test_income_statement_columns(microsoft):
    income = table(microsoft[1]["Part I, Item 1"], "Total revenue")
    assert income["units"] == "In millions, except per share amounts"
    assert [c[-4:] for c in income["columns"]] == ["2024", "2023"]
    assert row(income, "Total revenue") == ["65,585", "56,517"]


def test_statements_printed_under_item_15_are_filed_as_item_8(nvidia):
    _, sections = nvidia
    income = table(sections["Item 8"], "Gross profit")
    assert income["units"] == "In millions, except per share data"
    assert row(income, "Revenue") == ["$ 130,497", "$ 60,922", "$ 26,974"]


def test_block_ids_are_unique(nvidia):
    ids = [b["id"] for s in nvidia[0]["sections"] for b in s["blocks"]]
    assert len(ids) == len(set(ids))
