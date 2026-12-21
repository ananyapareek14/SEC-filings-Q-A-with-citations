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
from sec_qa.index.embedder import Embedder
from sec_qa.index.store import ChunkStore
from sec_qa.retrieve.dense import dense_search, filters_from_record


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


def run_retrieval_eval(
    cfg: Config, embedder: Embedder, store: ChunkStore, split: str, label: str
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
        filters = filters_from_record(rec, cfg.companies)
        if filters is None:
            skipped["needs_several_filter_groups"] += 1
            continue
        hits = dense_search(rec["question"], filters, store, embedder, cfg.retrieve.top_k)
        per_question.append(
            {
                "id": rec["id"],
                "type": rec["type"],
                "filters": filters,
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
        "metrics": recall_at_k(ranks, cfg.eval.ks),
        "metrics_by_type": by_type,
        "seconds_per_query": elapsed / max(len(per_question), 1),
        "per_question": per_question,
    }
    out_dir = ROOT / cfg.eval.results_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    path = out_dir / f"{stamp}_{split}_{label}.json"
    path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    result["path"] = str(path)
    return result


def format_summary(result: dict[str, Any]) -> str:
    lines = [
        f"split={result['split']}  n={result['n_questions']}  skipped={result['skipped']}",
        "  " + "  ".join(f"{k}={v:.2f}" for k, v in result["metrics"].items()),
    ]
    for t, m in result["metrics_by_type"].items():
        lines.append(
            f"  {t:9} n={m['n']:2}  "
            + "  ".join(
                f"{k.split('@')[1]}:{v:.2f}" for k, v in m.items() if k.startswith("recall")
            )
        )
    lines.append(f"written to {result['path']}")
    return "\n".join(lines)
