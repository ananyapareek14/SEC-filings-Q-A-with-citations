"""`python -m sec_qa.ingest --tickers AAPL MSFT --years 2024-2026`"""

from __future__ import annotations

import argparse
import logging

from sec_qa.config import ROOT, load_config, require_env
from sec_qa.ingest.client import EdgarClient
from sec_qa.ingest.edgar import download_filing, list_filings


def parse_years(text: str) -> range:
    first, _, last = text.partition("-")
    years = range(int(first), int(last or first) + 1)
    if not years:
        raise argparse.ArgumentTypeError(f"empty year range: {text}")
    return years


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and cache 10-K and 10-Q filings.")
    parser.add_argument("--tickers", nargs="+", required=True)
    parser.add_argument("--years", type=parse_years, required=True, help="fiscal years")
    parser.add_argument("--refresh", action="store_true", help="re-read the filing lists")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    cfg = load_config().ingest
    cache = ROOT / cfg.data_dir
    client = EdgarClient(
        require_env("SEC_USER_AGENT"),
        cfg.requests_per_second,
        cfg.timeout_seconds,
        cfg.max_retries,
        cfg.backoff_seconds,
    )
    total = 0
    for ticker in args.tickers:
        filings = list_filings(client, cache, ticker, args.years, cfg.forms, args.refresh)
        for filing in filings:
            done = download_filing(client, cache, filing)
            print(
                f"{done.ticker:5} {done.form_type:5} FY{done.fiscal_year} {done.fiscal_period}"
                f"  ends {done.period_end_date}  {done.accession_number}"
            )
        total += len(filings)
    print(f"{total} filings cached; {client.downloads} files downloaded in this run")


if __name__ == "__main__":
    main()
