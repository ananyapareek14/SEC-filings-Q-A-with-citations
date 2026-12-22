from types import SimpleNamespace

from sec_qa.config import load_config
from sec_qa.llm.client import GeminiClient, RateLimiter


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
