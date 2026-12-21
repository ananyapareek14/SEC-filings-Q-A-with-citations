"""Cross-encoder reranking: score (question, passage) pairs jointly and reorder."""

from __future__ import annotations

from typing import Any, Protocol


class Scorer(Protocol):
    def score(self, question: str, passages: list[str]) -> list[float]:
        """One relevance score per passage; higher is more relevant."""
        ...


class CrossEncoderScorer:
    def __init__(self, model: str, max_length: int, batch_size: int, fp16: bool) -> None:
        import torch
        from sentence_transformers import CrossEncoder

        device = "cuda" if torch.cuda.is_available() else "cpu"
        kwargs = {"torch_dtype": torch.float16} if fp16 and device == "cuda" else {}
        self.model = CrossEncoder(model, device=device, max_length=max_length, model_kwargs=kwargs)
        self.batch_size = batch_size

    def score(self, question: str, passages: list[str]) -> list[float]:
        pairs = [(question, p) for p in passages]
        scores = self.model.predict(pairs, batch_size=self.batch_size, show_progress_bar=False)
        return [float(s) for s in scores]


def rerank(
    question: str,
    chunks: list[dict[str, Any]],
    passages: list[str],
    scorer: Scorer,
    top_k: int,
) -> list[dict[str, Any]]:
    """Reorder `chunks` (with matching `passages` text) by cross-encoder score; keep top_k."""
    if len(chunks) != len(passages):
        raise ValueError("chunks and passages must line up")
    if not chunks:
        return []
    scores = scorer.score(question, passages)
    order = sorted(range(len(chunks)), key=lambda i: -scores[i])[:top_k]
    return [{**chunks[i], "score": scores[i], "first_stage_rank": i + 1} for i in order]
