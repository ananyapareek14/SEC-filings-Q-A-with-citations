"""HTTP access to EDGAR: identified, throttled and cached on disk."""

from __future__ import annotations

import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


class EdgarClient:
    def __init__(
        self,
        user_agent: str,
        requests_per_second: float,
        timeout_seconds: float,
        max_retries: int,
        backoff_seconds: float,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 0 < requests_per_second < 10:
            raise ValueError("EDGAR fair access requires fewer than 10 requests per second")
        self._http = httpx.Client(
            headers={"User-Agent": user_agent},
            timeout=timeout_seconds,
            follow_redirects=True,
            transport=transport,
        )
        self._interval = 1.0 / requests_per_second
        self._max_retries = max_retries
        self._backoff = backoff_seconds
        self._sleep = sleep
        self._last_request = float("-inf")
        self.downloads = 0

    def fetch(self, url: str, cache_path: Path, refresh: bool = False) -> Path:
        """Return `cache_path`, downloading `url` into it only if needed."""
        if cache_path.exists() and not refresh:
            return cache_path
        content = self._get(url)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        partial = cache_path.with_name(cache_path.name + ".part")
        partial.write_bytes(content)
        os.replace(partial, cache_path)  # an interrupted run never leaves a half file
        self.downloads += 1
        log.info("downloaded %s", url)
        return cache_path

    def _get(self, url: str) -> bytes:
        for attempt in range(self._max_retries + 1):
            self._throttle()
            response = self._http.get(url)
            if response.status_code in RETRY_STATUSES and attempt < self._max_retries:
                self._sleep(self._backoff * 2**attempt)
                continue
            response.raise_for_status()
            return response.content
        raise AssertionError("unreachable")

    def _throttle(self) -> None:
        wait = self._last_request + self._interval - time.monotonic()
        if wait > 0:
            self._sleep(wait)
        self._last_request = time.monotonic()
