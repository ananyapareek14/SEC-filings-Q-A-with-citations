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

### Follow-up: why do risk questions miss? (dense-baseline, 2026-12-21)

- Checked the 6 risk questions with rank > 3 (q019-q023, q025; q018 and q026 ranked 8 and 5).
- **Labels are fine:** for each, chunks matching the gold accession + section + page exist, and the
  question's key terms (H20, Digital Markets Act, tariffs, 22%) appear in them. Not a labelling bug.
- **Table chunks crowd out prose:** of the 80 chunks retrieved for the failing risk questions,
  65 are table chunks (mostly Item 8 financial tables) and only 2 are Item 1A text. Tables are
  36% of the corpus (1,837 of 5,156), so this is well above their share.
- **Hypothesis (untested):** each table chunk starts with a description line naming company, form
  and fiscal year, which mirrors how questions are worded ("Apple ... fiscal 2025 10-K").
- **Possible one-variable experiments:** hybrid BM25; shorter table description line; down-weighting
  or excluding table chunks for qualitative questions (needs a question-type signal).

### Diagnostic: table chunks excluded / table chunks only (dev split, 2026-12-21)

Not a candidate fix: it uses the answer type, which a real query does not have. Same index, same
filters as dense-baseline plus a `chunk_type` filter. Script and raw ranks are in the session
scratchpad, not in `eval/results/`. n = 29, so one question = 0.03 overall, 0.10 within a type.

| Recall@10 (R@3) | baseline | text only | tables only |
|---|---|---|---|
| risk (n=10) | 0.40 (0.20) | **0.70 (0.50)** | 0.20 (0.10) |
| revenue (n=10) | **1.00 (0.80)** | 0.60 (0.40) | 0.80 (0.70) |
| segment (n=5) | 0.80 (0.80) | 0.80 (0.40) | 0.80 (0.80) |
| compare (n=4) | 0.50 (0.50) | 0.50 (0.50) | 0.50 (0.50) |
| all (n=29) | 0.69 (0.55) | 0.66 (0.45) | 0.55 (0.48) |

- **Hypothesis supported, not fully explained:** removing tables moves 3 risk questions into the
  top 10 (q019, q020, q022; q018 improves from rank 8 to 4), so table crowding is a real cause.
- **Still missed with text only:** q021 (NVIDIA third-party suppliers), q023 (NVIDIA customer
  concentration), q025 (Microsoft competition). These are not table crowding; likely generic
  wording matching many Item 1A or Item 1 passages. Not yet investigated.
- **Tables are needed for numbers:** revenue falls 1.00 -> 0.60 without them. A blanket exclusion
  is wrong; any fix has to keep tables for figure questions.
- Two revenue questions (q016 employees, q017 purchase price) are prose-based and rank 1 text-only.
