from datetime import date

import pytest

from sec_qa.ingest.periods import dei_value, fiscal_period


@pytest.mark.parametrize(
    ("form", "report", "year_end", "expected"),
    [
        ("10-K", date(2025, 9, 27), "0926", (2025, "FY")),  # Apple
        ("10-Q", date(2025, 12, 27), "0926", (2026, "Q1")),
        ("10-Q", date(2025, 6, 28), "0926", (2025, "Q3")),
        ("10-K", date(2025, 6, 30), "0630", (2025, "FY")),  # Microsoft
        ("10-Q", date(2025, 9, 30), "0630", (2026, "Q1")),
        ("10-K", date(2026, 1, 25), "0131", (2026, "FY")),  # NVIDIA
        ("10-Q", date(2025, 4, 27), "0131", (2026, "Q1")),
        ("10-Q", date(2025, 10, 26), "0131", (2026, "Q3")),
        ("10-K", date(2027, 1, 2), "1231", (2026, "FY")),  # 53-week year spilling over
    ],
)
def test_fiscal_period(form, report, year_end, expected):
    assert fiscal_period(form, report, year_end) == expected


def test_non_quarter_end_is_rejected():
    with pytest.raises(ValueError):
        fiscal_period("10-Q", date(2025, 6, 30), "0630")


def test_dei_value_strips_nested_tags():
    tag = 'name="dei:DocumentFiscalYearFocus"'
    html = f'<ix:nonNumeric contextRef="c" {tag}><span>2025</span></ix:nonNumeric>'
    assert dei_value(html, "DocumentFiscalYearFocus") == "2025"
    assert dei_value(html, "DocumentFiscalPeriodFocus") is None
