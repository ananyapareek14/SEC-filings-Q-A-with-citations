# Experiments log

One variable per run. Results files live in `eval/results/` (gitignored) and record the git SHA,
config and per-question ranks. Numbers use the **dev split only**; the held-out split is
reserved for final reporting. Gold labels are still unreviewed drafts, so treat as provisional.

## 2026-12-21: dense-baseline

- **Setup:** bge-m3 dense search in Chroma, hard filters (ticker + fiscal year + form type) taken
  from the eval record, `embed_heading_path: true`, 700-token chunks, top_k 10.
- **Run:** `python -m sec_qa.eval --config configs/baseline.yaml --split dev --label dense-baseline`
  (file `20261221-144739_dev_dense-baseline.json`, run with an uncommitted working tree).
- **Dev set:** 29 scored questions. Skipped: 5 unanswerable (refusal accuracy, later) and 2
  comparisons that need several filter groups (needs the question parser).

| | R@1 | R@3 | R@5 | R@10 | n |
|---|---|---|---|---|---|
| all | 0.34 | 0.55 | 0.62 | 0.69 | 29 |
| revenue | 0.30 | 0.80 | 0.90 | 1.00 | 10 |
| segment | 0.60 | 0.80 | 0.80 | 0.80 | 5 |
| compare | 0.50 | 0.50 | 0.50 | 0.50 | 4 |
| risk | 0.20 | 0.20 | 0.30 | 0.40 | 10 |

- **Finding:** numeric questions are found by rank 10 but ranked low (R@1 0.30 vs R@10 1.00),
  which points to ranking, not recall. Risk questions are mostly not found at all (R@10 0.40).
- **Caveats:** the 4 compare questions are scored against a single filter group, so a gold passage
  in the other filing cannot be hit. Small n (a 10-question group moves 0.10 per question).
- **Next (one variable each):** (1) add BM25 for hybrid search; (2) add a reranker. Before that,
  look at why risk questions miss: retrieval, or gold page/section labels.
