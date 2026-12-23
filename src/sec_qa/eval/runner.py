"""Run retrieval over the labelled set and write a results file."""

from __future__ import annotations

import dataclasses
import json
import subprocess
import time
from datetime import UTC, datetime
from typing import Any

from sec_qa.config import ROOT, Config
from sec_qa.eval.metrics import first_hit_rank, is_holdout, recall_at_k
from sec_qa.index.store import Filters
from sec_qa.retrieve.filters import filters_from_record
from sec_qa.retrieve.parse_question import Filing, parse_question
from sec_qa.retrieve.search import Retriever


def git_state() -> dict[str, Any]:
    def run(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
        ).stdout.strip()

    return {"sha": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def select_questions(records: list[dict], split: str, holdout_fraction: float) -> list[dict]:
    held = {r["id"]: is_holdout(r["id"], holdout_fraction) for r in records}
    if split == "all":
        return records
    return [r for r in records if held[r["id"]] == (split == "heldout")]


def write_result(cfg: Config, result: dict[str, Any], split: str, label: str) -> str:
    out_dir = ROOT / cfg.eval.results_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"{stamp}_{split}_{label}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)


def question_groups(
    record: dict[str, Any], cfg: Config, catalog: list[Filing]
) -> list[Filters] | None:
    """Filter groups for a record, from its labels or by parsing its question."""
    if cfg.eval.filters_from == "record":
        filters = filters_from_record(record, cfg.companies)
        return None if filters is None else [filters]
    if cfg.eval.filters_from != "question":
        raise ValueError(
            f"eval.filters_from must be record or question, got {cfg.eval.filters_from!r}"
        )
    parsed = parse_question(
        record["question"], cfg.company_aliases, catalog, cfg.retrieve.max_groups
    )
    return parsed.groups


def run_retrieval_eval(
    cfg: Config, retriever: Retriever, split: str, label: str, catalog: list[Filing]
) -> dict[str, Any]:
    records = [
        json.loads(line)
        for line in (ROOT / cfg.eval.questions).read_text(encoding="utf-8").splitlines()
    ]
    chosen = select_questions(records, split, cfg.eval.holdout_fraction)

    per_question, skipped = [], {"unanswerable": 0, "needs_several_filter_groups": 0}
    started = time.time()
    for rec in chosen:
        if rec["type"] == "unanswerable":
            skipped["unanswerable"] += 1  # scored by refusal accuracy, not retrieval
            continue
        groups = question_groups(rec, cfg, catalog)
        if groups is None:
            skipped["needs_several_filter_groups"] += 1
            continue
        # A question the parser cannot place retrieves nothing and counts as a miss.
        hits = retriever.search_groups(rec["question"], groups) if groups else []
        gold = {g["accession"] for g in rec["gold_chunks"]}
        per_question.append(
            {
                "id": rec["id"],
                "type": rec["type"],
                "filters": groups,
                "gold_filing_retrieved": any(h["accession_number"] in gold for h in hits),
                "rank": first_hit_rank(hits, rec["gold_chunks"]),
                "retrieved": [
                    {k: h[k] for k in ("chunk_id", "section", "page_start", "page_end", "score")}
                    for h in hits
                ],
            }
        )
    elapsed = time.time() - started

    ranks = [q["rank"] for q in per_question]
    by_type = {
        t: {"n": len(rs), **recall_at_k(rs, cfg.eval.ks)}
        for t in sorted({q["type"] for q in per_question})
        if (rs := [q["rank"] for q in per_question if q["type"] == t])
    }
    result = {
        "label": label,
        "split": split,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "git": git_state(),
        "config": dataclasses.asdict(cfg),
        "n_questions": len(per_question),
        "skipped": skipped,
        "gold_filing_coverage": sum(q["gold_filing_retrieved"] for q in per_question)
        / max(len(per_question), 1),
        "metrics": recall_at_k(ranks, cfg.eval.ks),
        "metrics_by_type": by_type,
        "seconds_per_query": elapsed / max(len(per_question), 1),
        "per_question": per_question,
    }
    result["path"] = write_result(cfg, result, split, label)
    return result


def format_summary(result: dict[str, Any]) -> str:
    lines = [
        f"split={result['split']}  n={result['n_questions']}  skipped={result['skipped']}",
        "  " + "  ".join(f"{k}={v:.2f}" for k, v in result["metrics"].items()),
    ]
    lines.append(f"  gold filing retrieved: {result['gold_filing_coverage']:.2f}")
    for t, m in result["metrics_by_type"].items():
        lines.append(
            f"  {t:9} n={m['n']:2}  "
            + "  ".join(
                f"{k.split('@')[1]}:{v:.2f}" for k, v in m.items() if k.startswith("recall")
            )
        )
    lines.append(f"written to {result['path']}")
    return "\n".join(lines)
