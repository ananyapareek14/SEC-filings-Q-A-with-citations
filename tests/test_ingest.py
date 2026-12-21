import json

import httpx

from sec_qa.ingest.client import EdgarClient
from sec_qa.ingest.edgar import download_filing, list_filings

SUBMISSIONS = {
    "name": "Example Corp",
    "fiscalYearEnd": "0630",
    "filings": {
        "recent": {
            "form": ["10-K/A", "10-K", "10-Q", "8-K", "10-K"],
            "reportDate": ["2025-06-30", "2025-06-30", "2025-09-30", "2025-09-30", "2022-06-30"],
            "filingDate": ["2025-09-01", "2025-07-30", "2025-10-29", "2025-10-29", "2022-07-28"],
            "accessionNumber": ["a-4", "a-1", "a-2", "a-3", "a-0"],
            "primaryDocument": ["d.htm"] * 5,
        }
    },
}


def make_client(requests: list[httpx.Request], fail_first: int = 0) -> EdgarClient:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) <= fail_first:
            return httpx.Response(429)
        url = str(request.url)
        if url.endswith("company_tickers.json"):
            return httpx.Response(200, json={"0": {"ticker": "EXM", "cik_str": 42}})
        if "submissions" in url:
            return httpx.Response(200, content=json.dumps(SUBMISSIONS))
        return httpx.Response(200, text="<html>filing</html>")

    return EdgarClient(
        "Test test@invalid.test",
        5,
        5,
        2,
        0,
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
    )


def run(client, cache):
    filings = list_filings(client, cache, "exm", range(2025, 2027), ["10-K", "10-Q"])
    return [download_filing(client, cache, f) for f in filings]


def test_selects_originals_in_range_and_caches(tmp_path):
    requests: list[httpx.Request] = []
    filings = run(make_client(requests), tmp_path)

    assert [f.accession_number for f in filings] == ["a-1", "a-2"]
    assert [(f.fiscal_year, f.fiscal_period) for f in filings] == [(2025, "FY"), (2026, "Q1")]
    assert filings[0].cik == "0000000042"
    assert all(r.headers["User-Agent"] == "Test test@invalid.test" for r in requests)
    assert (tmp_path / "a-1" / "metadata.json").exists()

    again: list[httpx.Request] = []
    run(make_client(again), tmp_path)
    assert again == []


def test_retries_when_rate_limited(tmp_path):
    requests: list[httpx.Request] = []
    client = make_client(requests, fail_first=2)
    client.fetch("https://www.sec.gov/files/company_tickers.json", tmp_path / "t.json")
    assert len(requests) == 3 and client.downloads == 1
