"""Configuration from YAML, secrets from environment variables (or .env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "baseline.yaml"


@dataclass(frozen=True)
class LLMConfig:
    answer_model: str
    dev_model: str
    judge_model: str
    temperature: float
    requests_per_minute: float
    max_retries: int
    backoff_seconds: float
    cache_dir: str
    timeout_seconds: float
    fallback_model: str  # empty = no fallback
    fallback_base_url: str
    fallback_reasoning_effort: str


@dataclass(frozen=True)
class AnswerConfig:
    max_attempts: int


@dataclass(frozen=True)
class IngestConfig:
    data_dir: str
    forms: list[str]
    requests_per_second: float
    timeout_seconds: float
    max_retries: int
    backoff_seconds: float


@dataclass(frozen=True)
class ChunkConfig:
    tokenizer: str
    max_tokens: int
    overlap_tokens: int
    min_tokens: int
    caption_tokens: int
    one_heading_sections: list[str]
    skip_sections: list[str]


@dataclass(frozen=True)
class IndexConfig:
    embedding_model: str
    max_seq_length: int
    batch_size: int
    fp16: bool
    index_dir: str
    collection: str
    embed_heading_path: bool


@dataclass(frozen=True)
class RetrieveConfig:
    mode: str
    top_k: int
    min_per_group: int
    max_groups: int
    candidates: int
    rrf_k: int
    rerank_model: str
    rerank_candidates: int
    rerank_max_length: int
    rerank_batch_size: int


@dataclass(frozen=True)
class EvalConfig:
    ks: list[int]
    holdout_fraction: float
    filters_from: str
    questions: str
    results_dir: str
    spot_check_fraction: float
    planted_citations: int
    judge_seed: int


@dataclass(frozen=True)
class Config:
    llm: LLMConfig
    answer: AnswerConfig
    ingest: IngestConfig
    chunk: ChunkConfig
    index: IndexConfig
    retrieve: RetrieveConfig
    eval: EvalConfig
    companies: dict[str, str]
    company_aliases: dict[str, list[str]]


def load_config(path: Path = DEFAULT_CONFIG) -> Config:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Config(
        llm=LLMConfig(**raw["llm"]),
        answer=AnswerConfig(**raw["answer"]),
        ingest=IngestConfig(**raw["ingest"]),
        chunk=ChunkConfig(**raw["chunk"]),
        index=IndexConfig(**raw["index"]),
        retrieve=RetrieveConfig(**raw["retrieve"]),
        eval=EvalConfig(**raw["eval"]),
        companies=raw["companies"],
        company_aliases=raw["company_aliases"],
    )


def require_env(name: str) -> str:
    load_dotenv(ROOT / ".env")
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is not set. Add it to {ROOT / '.env'} (see .env.example).")
    return value
