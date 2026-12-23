"""Gemini and Groq clients with an on-disk response cache, a rate limiter and retries.

`build_llm` gives Gemini a Groq fallback when `llm.fallback_model` and GROQ_API_KEY are set.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Protocol

import httpx
from dotenv import load_dotenv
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
    seconds: float | None = None  # duration of the API call that produced the reply
    model: str = ""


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


class CachedClient:
    """Answers identical requests from disk; subclasses make the API call."""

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
            stored = json.loads(path.read_text(encoding="utf-8"))
            return Reply(**{**stored, "cached": True, "model": self.model})
        reply = replace(self._call(system, prompt, schema), model=self.model)
        if reply.text:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(reply)), encoding="utf-8")
        return reply

    def _call(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        raise NotImplementedError

    def _backoff(self, provider: str, code: int, attempt: int, at_least: float = 0.0) -> None:
        delay = max(self.cfg.backoff_seconds * 2**attempt, at_least)
        log.warning("%s error %s; retrying in %.0fs", provider, code, delay)
        self.sleep(delay)


class GeminiClient(CachedClient):
    _quota_error: errors.APIError | None = None  # set once the daily quota is used up

    def _call(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        if self._quota_error:
            raise self._quota_error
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
            started = time.monotonic()
            try:
                response = self._client.models.generate_content(
                    model=self.model, contents=prompt, config=config
                )
                break
            except errors.APIError as error:
                if error.code == 429 and "PerDay" in str(error):
                    self._quota_error = error  # waiting seconds will not bring it back
                    raise
                if error.code not in RETRY_CODES or attempt == self.cfg.max_retries:
                    raise
                self._backoff("Gemini", error.code, attempt)
        seconds = time.monotonic() - started
        usage = response.usage_metadata
        return Reply(
            text=response.text or "",
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=(usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0),
            seconds=seconds,
        )


def strict_schema(node: Any) -> Any:
    """Groq's strict mode wants every property required and no additional properties."""
    if isinstance(node, list):
        return [strict_schema(item) for item in node]
    if not isinstance(node, dict):
        return node
    out = {key: strict_schema(value) for key, value in node.items() if key != "default"}
    if "properties" in out:
        out |= {"required": list(out["properties"]), "additionalProperties": False}
    return out


class GroqClient(CachedClient):
    """Groq's OpenAI-compatible chat completions API."""

    def _call(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        if self._client is None:
            self._client = httpx.Client(
                base_url=self.cfg.fallback_base_url,
                headers={"Authorization": f"Bearer {require_env('GROQ_API_KEY')}"},
                timeout=self.cfg.timeout_seconds,
            )
        body = {
            "model": self.model,
            "temperature": self.cfg.temperature,
            "reasoning_effort": self.cfg.fallback_reasoning_effort,
            "include_reasoning": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": strict_schema(schema)},
            },
        }
        for attempt in range(self.cfg.max_retries + 1):
            self.limiter.wait()
            started = time.monotonic()
            response = self._client.post("/chat/completions", json=body)
            # Groq's strict mode sometimes fails to produce the JSON; another try can succeed.
            bad_json = response.status_code == 400 and "json_validate_failed" in response.text
            retryable = bad_json or response.status_code in RETRY_CODES
            if not retryable or attempt == self.cfg.max_retries:
                break
            # Groq says how long a rate limit lasts; a long wait means a daily limit.
            wait = float(response.headers.get("retry-after") or 0)
            if wait > self.cfg.timeout_seconds:
                break
            self._backoff("Groq", response.status_code, attempt, wait)
        seconds = time.monotonic() - started
        if response.is_error:  # the body says which limit was hit
            raise RuntimeError(f"Groq error {response.status_code}: {response.text}")
        data = response.json()
        usage = data["usage"]
        return Reply(
            text=data["choices"][0]["message"]["content"] or "",
            input_tokens=usage["prompt_tokens"],
            # total - input includes reasoning tokens, which are billed
            output_tokens=usage["total_tokens"] - usage["prompt_tokens"],
            seconds=seconds,
        )


class FallbackClient:
    """Uses `fallback` when `primary` is overloaded or out of quota."""

    def __init__(self, primary: LLM, fallback: LLM) -> None:
        self.primary, self.fallback = primary, fallback

    def generate(self, system: str, prompt: str, schema: dict[str, Any]) -> Reply:
        try:
            return self.primary.generate(system, prompt, schema)
        except errors.APIError as error:
            if error.code not in RETRY_CODES:
                raise
            log.warning("Gemini unavailable (%s); using the fallback model", error.code)
        return self.fallback.generate(system, prompt, schema)


def build_llm(cfg: LLMConfig, model: str) -> LLM:
    """A gemini-* model gets the fallback if one is configured; any other model is a Groq one."""
    if not model.startswith("gemini"):
        return GroqClient(cfg, model)
    primary = GeminiClient(cfg, model)
    load_dotenv(ROOT / ".env")
    if cfg.fallback_model and os.environ.get("GROQ_API_KEY", "").strip():
        return FallbackClient(primary, GroqClient(cfg, cfg.fallback_model))
    return primary
