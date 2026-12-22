"""Gemini client with an on-disk response cache, a rate limiter and retries."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Protocol

from google import genai
from google.genai import errors

from sec_qa.config import ROOT, LLMConfig, require_env

log = logging.getLogger(__name__)

RETRY_CODES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Reply:
    text: str
    input_tokens: int
    output_tokens: int  # includes thinking tokens, which are billed as output
    cached: bool = False


class LLM(Protocol):
    def generate(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        """One JSON reply that follows `schema`."""
        ...


class RateLimiter:
    """Keeps calls at least 60 / requests_per_minute seconds apart."""

    def __init__(
        self,
        requests_per_minute: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.interval = 60.0 / requests_per_minute
        self.clock, self.sleep = clock, sleep
        self.next_allowed = 0.0

    def wait(self) -> None:
        delay = self.next_allowed - self.clock()
        if delay > 0:
            self.sleep(delay)
        self.next_allowed = self.clock() + self.interval


class GeminiClient:
    def __init__(
        self,
        cfg: LLMConfig,
        model: str,
        client: Any = None,
        cache_dir: Path | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cfg, self.model, self.sleep = cfg, model, sleep
        self.cache_dir = cache_dir or ROOT / cfg.cache_dir
        self.limiter = RateLimiter(cfg.requests_per_minute, sleep=sleep)
        self._client = client

    def generate(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        request = [self.model, self.cfg.temperature, system, prompt, schema]
        key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            return Reply(**{**json.loads(path.read_text(encoding="utf-8")), "cached": True})
        reply = self._call(system, prompt, schema)
        if reply.text:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(reply)), encoding="utf-8")
        return reply

    def _call(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        if self._client is None:
            self._client = genai.Client(api_key=require_env("GEMINI_API_KEY"))
        config = {
            "system_instruction": system,
            "temperature": self.cfg.temperature,
            "response_mime_type": "application/json",
            "response_json_schema": schema,
        }
        for attempt in range(self.cfg.max_retries + 1):
            self.limiter.wait()
            try:
                response = self._client.models.generate_content(
                    model=self.model, contents=prompt, config=config
                )
                break
            except errors.APIError as error:
                if error.code not in RETRY_CODES or attempt == self.cfg.max_retries:
                    raise
                delay = self.cfg.backoff_seconds * 2**attempt
                log.warning("Gemini error %s; retrying in %.0fs", error.code, delay)
                self.sleep(delay)
        usage = response.usage_metadata
        return Reply(
            text=response.text or "",
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=(usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
        )
