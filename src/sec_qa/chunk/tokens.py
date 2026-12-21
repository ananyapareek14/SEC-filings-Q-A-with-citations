"""Token counting with the embedding model's own tokenizer."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache

from tokenizers import Tokenizer

TokenCounter = Callable[[str], int]


def load_counter(model: str) -> TokenCounter:
    """Downloads tokenizer.json once; later runs read it from the Hugging Face cache."""
    tokenizer = Tokenizer.from_pretrained(model)

    @cache
    def count(text: str) -> int:
        return len(tokenizer.encode(text, add_special_tokens=False).ids)

    return count
