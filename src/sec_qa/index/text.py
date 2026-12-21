"""Pure helpers: what text gets embedded, and which fields become filterable metadata."""

from __future__ import annotations

from typing import Any

# Everything in a chunk record except the text is stored as metadata. Chroma only accepts
# str/int/float/bool values, which is all the chunk schema contains.
TEXT_FIELD = "text"


def embedding_text(chunk: dict[str, Any], with_heading_path: bool) -> str:
    """Text sent to the embedding model. Table chunks already start with a description line."""
    if with_heading_path and chunk["chunk_type"] == "text":
        return f"{chunk['heading_path']}\n\n{chunk[TEXT_FIELD]}"
    return chunk[TEXT_FIELD]


def chunk_metadata(chunk: dict[str, Any]) -> dict[str, str | int | float | bool]:
    return {k: v for k, v in chunk.items() if k != TEXT_FIELD}
