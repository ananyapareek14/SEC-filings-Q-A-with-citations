from types import SimpleNamespace

import httpx
import pytest
from google.genai import errors

from sec_qa.answer.models import Draft
from sec_qa.config import load_config
from sec_qa.llm.client import (
    FallbackClient,
    GeminiClient,
    GroqClient,
    RateLimiter,
    Reply,
    strict_schema,
)


def test_identical_requests_are_answered_from_the_cache(tmp_path):
    calls = []

    def generate_content(**kwargs):
        calls.append(kwargs)
        usage = SimpleNamespace(
            prompt_token_count=5, candidates_token_count=2, thoughts_token_count=None
        )
        return SimpleNamespace(text="{}", usage_metadata=usage)

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    client = GeminiClient(load_config().llm, "m", client=fake, cache_dir=tmp_path)
    first = client.generate("s", "p", {})
    second = client.generate("s", "p", {})
    assert len(calls) == 1
    assert (first.cached, second.cached, second.output_tokens) == (False, True, 2)


def test_rate_limiter_spaces_calls():
    slept = []
    limiter = RateLimiter(30, clock=lambda: 100.0, sleep=slept.append)
    limiter.wait()
    limiter.wait()
    assert slept == [2.0]


def test_groq_reply_is_parsed_and_cached(tmp_path):
    body = {
        "choices": [{"message": {"content": "{}"}}],
        "usage": {"prompt_tokens": 32, "completion_tokens": 119, "total_tokens": 151},
    }
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=body))
    http = httpx.Client(transport=transport, base_url="https://example.test/v1")
    client = GroqClient(load_config().llm, "g", client=http, cache_dir=tmp_path)
    first, second = client.generate("s", "p", {}), client.generate("s", "p", {})
    assert (first.text, first.output_tokens, first.model) == ("{}", 119, "g")
    assert second.cached and second.model == "g"


def test_strict_schema_requires_every_property():
    schema = strict_schema(Draft.model_json_schema())
    claim = schema["$defs"]["Claim"]
    assert claim["required"] == ["text", "citations", "calculation"]
    assert claim["additionalProperties"] is False
    assert "default" not in claim["properties"]["calculation"]


class Failing:
    def __init__(self, code):
        self.code = code

    def generate(self, system, prompt, schema):
        raise errors.APIError(self.code, {"error": {"message": "x"}})


class Working:
    def generate(self, system, prompt, schema):
        return Reply("{}", 1, 1, model="backup")


def test_fallback_only_for_overload_or_quota():
    for code in (429, 503):
        assert FallbackClient(Failing(code), Working()).generate("s", "p", {}).model == "backup"
    with pytest.raises(errors.APIError):
        FallbackClient(Failing(400), Working()).generate("s", "p", {})


def test_daily_quota_is_not_retried(tmp_path):
    calls = []

    def generate_content(**kwargs):
        calls.append(1)
        raise errors.APIError(429, {"error": {"message": "GenerateRequestsPerDayPerProject"}})

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    client = GeminiClient(load_config().llm, "m", client=fake, cache_dir=tmp_path)
    for prompt in ("p", "q"):
        with pytest.raises(errors.APIError):
            client.generate("s", prompt, {})
    assert len(calls) == 1


def test_groq_retries_when_it_fails_to_produce_json(tmp_path):
    good = {
        "choices": [{"message": {"content": "{}"}}],
        "usage": {"prompt_tokens": 1, "total_tokens": 2},
    }
    replies = [
        httpx.Response(400, json={"error": {"code": "json_validate_failed"}}),
        httpx.Response(200, json=good),
    ]
    transport = httpx.MockTransport(lambda request: replies.pop(0))
    http = httpx.Client(transport=transport, base_url="https://example.test/v1")
    client = GroqClient(
        load_config().llm, "g", client=http, cache_dir=tmp_path, sleep=lambda _: None
    )
    client.limiter.interval = 0
    assert client.generate("s", "p", {}).text == "{}"
