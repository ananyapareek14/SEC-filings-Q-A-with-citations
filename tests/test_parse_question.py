import pytest

from sec_qa.retrieve.parse_question import Filing, parse_question

ALIASES = {"AAPL": ["Apple"], "MSFT": ["Microsoft"], "NVDA": ["NVIDIA"]}
CATALOG = [Filing(t, "10-K", y, "FY", f"{y}-09-27") for t in ALIASES for y in (2024, 2025)] + [
    Filing("AAPL", "10-Q", 2025, "Q1", "2024-12-28"),
    Filing("AAPL", "10-Q", 2025, "Q3", "2025-06-28"),
]


def parse(question, max_groups=6):
    return parse_question(question, ALIASES, CATALOG, max_groups)


def keys(question):
    return [
        (g["ticker"], g["form_type"], g["fiscal_year"], g.get("fiscal_period"))
        for g in parse(question).groups
    ]


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Apple revenue in fiscal 2025?", [("AAPL", "10-K", 2025, None)]),
        ("AAPL FY25 revenue", [("AAPL", "10-K", 2025, None)]),
        ("Apple sales in the first quarter of fiscal 2025", [("AAPL", "10-Q", 2025, "Q1")]),
        ("Apple sales for the first nine months of 2025", [("AAPL", "10-Q", 2025, "Q3")]),
        # A period end date picks its own filing, whatever calendar year it falls in.
        ("Apple assets as of December 28, 2024", [("AAPL", "10-Q", 2025, "Q1")]),
    ],
)
def test_single_filing(question, expected):
    assert keys(question) == expected


def test_comparisons_get_one_group_per_company_and_year():
    assert keys("Apple vs Microsoft from fiscal 2024 to 2025") == [
        ("AAPL", "10-K", 2024, None),
        ("AAPL", "10-K", 2025, None),
        ("MSFT", "10-K", 2024, None),
        ("MSFT", "10-K", 2025, None),
    ]


def test_figures_and_form_names_are_not_years():
    assert keys("Did Apple's 10-K for 2025 report $2,024 million?") == [
        ("AAPL", "10-K", 2025, None)
    ]


def test_missing_company_or_year_asks():
    assert "Which company" in parse("Tesla revenue in 2025").message
    assert "Which fiscal year" in parse("Should I buy Apple stock?").message


def test_unindexed_years_are_noted_or_declined():
    partial = parse("Why was Apple's tax rate higher in fiscal 2024 than in fiscal 2023?")
    assert [g["fiscal_year"] for g in partial.groups] == [2024]
    assert "fiscal 2023" in partial.notes[0]
    assert "don't cover" in parse("Apple revenue in fiscal 2019").message


def test_too_many_filings_asks_to_narrow():
    result = parse("Apple, Microsoft and NVIDIA in 2024 and 2025", max_groups=4)
    assert result.groups == [] and "limit 4" in result.message
