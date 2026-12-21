"""Find 10-K and 10-Q filings for a ticker and cache them under data/raw/<accession>/."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, replace
from datetime import date
from pathlib import Path

from sec_qa.ingest.client import EdgarClient
from sec_qa.ingest.periods import dei_value, fiscal_period

log = logging.getLogger(__name__)

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS_URL = "https://data.sec.gov/submissions/{name}"
ARCHIVE_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accession}/{document}"


@dataclass(frozen=True)
class Filing:
    company: str
    ticker: str
    cik: str
    form_type: str
    fiscal_year: int
    fiscal_period: str
    period_end_date: str
    filing_date: str
    accession_number: str
    source_url: str


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def lookup_cik(client: EdgarClient, cache: Path, ticker: str, refresh: bool = False) -> str:
    path = client.fetch(TICKERS_URL, cache / "_sec" / "company_tickers.json", refresh)
    for entry in _read_json(path).values():
        if entry["ticker"] == ticker.upper():
            return str(entry["cik_str"]).zfill(10)
    raise ValueError(f"Unknown ticker: {ticker}")


def _rows(columns: dict) -> list[dict]:
    """The submissions API stores filings column by column."""
    return [
        dict(zip(columns, values, strict=True)) for values in zip(*columns.values(), strict=True)
    ]


def list_filings(
    client: EdgarClient,
    cache: Path,
    ticker: str,
    years: range,
    forms: list[str],
    refresh: bool = False,
) -> list[Filing]:
    cik = lookup_cik(client, cache, ticker, refresh)

    def submissions(name: str) -> dict:
        url = SUBMISSIONS_URL.format(name=name)
        return _read_json(client.fetch(url, cache / "_sec" / name, refresh))

    main = submissions(f"CIK{cik}.json")
    rows = _rows(main["filings"]["recent"])
    # Older filings are paged out; a fiscal year can start in the calendar year before it.
    for page in main["filings"].get("files", []):
        if page["filingTo"] >= f"{years.start - 1}-01-01":
            rows += _rows(submissions(page["name"]))

    by_period: dict[tuple[int, str], Filing] = {}
    for row in sorted(rows, key=lambda r: r["filingDate"]):
        if row["form"] not in forms or not row["reportDate"]:
            continue
        if int(row["reportDate"][:4]) < years.start - 1:
            continue
        year, period = fiscal_period(
            row["form"], date.fromisoformat(row["reportDate"]), main["fiscalYearEnd"]
        )
        if year not in years:
            continue
        filing = Filing(
            company=main["name"],
            ticker=ticker.upper(),
            cik=cik,
            form_type=row["form"],
            fiscal_year=year,
            fiscal_period=period,
            period_end_date=row["reportDate"],
            filing_date=row["filingDate"],
            accession_number=row["accessionNumber"],
            source_url=ARCHIVE_URL.format(
                cik=int(cik),
                accession=row["accessionNumber"].replace("-", ""),
                document=row["primaryDocument"],
            ),
        )
        by_period.setdefault((year, period), filing)  # earliest filing wins
    return sorted(by_period.values(), key=lambda f: f.period_end_date)


def download_filing(client: EdgarClient, cache: Path, filing: Filing) -> Filing:
    """Cache the primary document and metadata. The filing's own XBRL tags win."""
    folder = cache / filing.accession_number
    document = client.fetch(filing.source_url, folder / "primary.htm")
    html = document.read_text(encoding="utf-8", errors="replace")

    year = dei_value(html, "DocumentFiscalYearFocus")
    period = dei_value(html, "DocumentFiscalPeriodFocus")
    checked = replace(
        filing,
        fiscal_year=int(year) if year else filing.fiscal_year,
        fiscal_period=period or filing.fiscal_period,
    )
    if checked != filing:
        log.warning(
            "%s %s: filing says FY%s %s, dates imply FY%s %s; using the filing",
            filing.ticker,
            filing.accession_number,
            checked.fiscal_year,
            checked.fiscal_period,
            filing.fiscal_year,
            filing.fiscal_period,
        )
    (folder / "metadata.json").write_text(json.dumps(asdict(checked), indent=2), encoding="utf-8")
    return checked
