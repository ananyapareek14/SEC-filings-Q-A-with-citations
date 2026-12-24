# Experiments log

One variable per run. Results files live in `eval/results/` (gitignored) and record the git SHA,
config and per-question ranks. Numbers use the **dev split only**; the held-out split is
reserved for final reporting. Gold labels were reviewed on 2026-12-21 (see "label review applied"
below), but some were adjusted after seeing retrieval output, so treat numbers as provisional.
Entries written before that review still describe the labels as unreviewed.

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

## 2026-12-21: BM25 and hybrid (reciprocal rank fusion) vs dense

- **Change (one variable: `retrieve.mode`):** dense -> bm25 -> hybrid. BM25 is a small in-repo
  implementation (k1 1.5, b 0.75, IDF over the whole corpus, scored on the filtered subset only).
  Hybrid fuses the top 50 of each with RRF (k = 60). Same index, filters, chunks and dev split.
- **Runs:** `dense-baseline`, `bm25-only`, `hybrid-rrf` in `eval/results/` (all run with an
  uncommitted working tree). Dev split, n = 29.

| Recall@k | R@1 | R@3 | R@5 | R@10 |
|---|---|---|---|---|
| dense | 0.34 | 0.55 | 0.62 | 0.69 |
| bm25 only | **0.48** | 0.62 | **0.76** | **0.76** |
| hybrid (RRF) | 0.31 | 0.62 | 0.72 | 0.72 |

| R@10 by type | dense | bm25 | hybrid |
|---|---|---|---|
| risk (10) | 0.40 | **1.00** | 0.70 |
| revenue (10) | **1.00** | 0.60 | 0.80 |
| segment (5) | 0.80 | 0.80 | 0.80 |
| compare (4) | 0.50 | 0.50 | 0.50 |

- **Finding 1: the two retrievers are complementary.** BM25 finds all 10 risk questions in the top
  10 (exact terms: H20, tariffs, Digital Markets Act); dense is better on revenue figure questions
  (BM25 misses q008, q010, q012, q014 entirely).
- **Finding 2: plain RRF did not capture both.** Hybrid is a compromise: better than dense on
  recall@10 (+0.03) but below BM25 alone, and its R@1 (0.31) is the lowest. Three risk questions
  that BM25 ranks 1st, 5th and 1st (q021, q023, q025) fall out of the hybrid top 10. A chunk
  that only one retriever ranks highly scores less than chunks both rank moderately.
- **Caveat:** n = 29; one question is 0.03 overall and 0.10 within a type. Differences of one or
  two questions (dense vs hybrid) are not evidence. The BM25 risk result (10/10) is the one clear
  signal. Gold labels are still unreviewed.
- **Next (one variable each):** (1) weighted fusion (e.g. weight BM25 higher) or a larger
  candidate pool; (2) a cross-encoder reranker over the fused top 20-30; (3) shorten the table
  description line. Do not pick weights by tuning on the whole set; keep the held-out split unused.

## 2026-12-21: cross-encoder reranker on top of hybrid

- **Change (one variable: `retrieve.rerank_model`):** hybrid-rrf first stage returns its top 30;
  `BAAI/bge-reranker-v2-m3` (fp16, max 1024 tokens per pair) rescores them and the top 10 are kept.
  Passage text is the same string that was embedded (heading path + text). Config:
  `configs/hybrid_rerank.yaml`. Run `hybrid-rerank`; dev split, n = 29; uncommitted working tree.

| Recall@k | R@1 | R@3 | R@5 | R@10 | s/query |
|---|---|---|---|---|---|
| dense | 0.34 | 0.55 | 0.62 | 0.69 | |
| bm25 only | 0.48 | 0.62 | 0.76 | 0.76 | |
| hybrid (RRF) | 0.31 | 0.62 | 0.72 | 0.72 | 0.06 |
| **hybrid + rerank** | 0.41 | **0.83** | **0.90** | **1.00** | 0.56 |

| R@10 (R@3) by type | hybrid | hybrid + rerank |
|---|---|---|
| revenue (10) | 0.80 (0.70) | 1.00 (1.00) |
| risk (10) | 0.70 (0.50) | 1.00 (0.70) |
| segment (5) | 0.80 (0.80) | 1.00 (1.00) |
| compare (4) | 0.50 (0.50) | 1.00 (0.50) |

- **Finding:** every dev question now has its gold passage in the top 10, including the three that
  dense and hybrid missed (q021 rank 8, q023 rank 5, q025 rank 4). The cross-encoder recovers
  chunks the first stage ranked low, so the 30-chunk pool already contained them.
- **R@1 is still only 0.41:** ranks are 1 (12 questions) or 2 (10); 7 more are 3-8. Rank-2 hits are
  common; not yet checked whether the rank-1 chunk is a near-duplicate (adjacent page, another
  year's wording) or the gold label points at a narrower page than where the text sits.
- **Cost:** about 0.56 s per query against 0.06 s (GPU, 30 pairs), plus a ~2 GB model to load.
- **Caveats:** n = 29, labels unreviewed, compare questions scored against one filter group, and R@10
  of 1.00 on a small set is likely optimistic. Held-out split has not been used.
- **Not tested:** whether the gain comes from the reranker alone (rerank on dense-only or BM25-only
  first stage would show this), or the pool size (30). Each is a separate one-variable run.

### Follow-up: why is hybrid+rerank R@1 only 0.41? (2026-12-21)

- Looked at the 17 dev questions whose first gold hit is not rank 1. In 14 the rank-1 chunk is in a
  different section from the gold label (typically Item 7 MD&A vs Item 8 statements; 10-Q
  Part I Item 1 vs Item 2); in 3 it is the same section.
- **For the 11 with a figure in the gold answer, the rank-1 chunk contains the figure in 8** (q043's
  only missing number is the derived difference). The same fact is stated in two places and each
  gold record names one of them, so R@1 counts a valid answer as a miss.
- **Genuine misses:** q005, q032, q035 (figure absent from rank 1). The 6 qualitative cases (q018, q019,
  q021, q023, q025, q027) need a read by hand; e.g. q019's rank-1 chunk is a Cover chunk.
- **Implication:** R@1 and R@3 are understated by single-location labels, so R@10 is the more
  trustworthy number for now. Proposed fix (needs user approval, labels are theirs to review): add
  the second valid location to `gold_chunks` where it holds the same figure. `gold_chunks` is already
  a list, so no schema change.

## 2026-12-21: label review applied; all four runs re-scored

- **Label changes (user-approved):** a second valid `gold_chunks` location added for q001, q010, q012,
  q017, q022, q038, q043, q044 (same figure stated in MD&A and in the statements), q018 (Item 1A p.7 holds
  the "business interruption would exacerbate" point used in the gold answer) and q023 (Item 7 p.41
  repeats the 22% / 14% customer concentration). No gold answer text changed. The 7 unanswerable
  questions were checked against the full corpus and hold up (q048 is the closest: only *Microsoft
  Cloud* is given in dollars, never Azure alone). Nine of ten risk gold answers were checked against
  the full cited text; q018 was the only one that relied on a second page.
- **Method:** retrieval does not depend on labels, so the saved top-10 lists of the four dev runs were
  re-scored against the new labels. Under the old labels the re-scoring reproduces every stored rank,
  so nothing else changed.

| Recall@k, dev n = 29 | R@1 | R@3 | R@5 | R@10 |
|---|---|---|---|---|
| dense | 0.45 | 0.66 | 0.72 | 0.79 |
| bm25 only | 0.55 | 0.72 | 0.86 | 0.86 |
| hybrid (RRF) | 0.48 | 0.79 | 0.86 | 0.90 |
| **hybrid + rerank** | **0.76** | **0.93** | **0.97** | **1.00** |

- **The ordering of methods is unchanged; the gaps are clearer.** Hybrid now beats BM25-only from R@3
  upward, and the reranker leads everywhere. R@1 for hybrid + rerank rose from 0.41 to 0.76, confirming
  that most of the earlier "second place" results were label gaps and not retrieval errors.
- **Genuine retrieval misses remaining (reranker):** q019 (rank 1 is a Cover chunk that only lists tariffs
  as an example), q021 (an Item 8 receivables note), q025 (Item 7 overview, not the Item 1A competition
  risk), q027 (a table chunk about inventory provisions), plus q005, q032, q035 where the figure is absent
  from rank 1.
- **Caveat:** labels were adjusted after seeing retrieval output, which can favour the methods that were
  already ranking those chunks first. All methods were re-scored with the same labels, but treat absolute
  numbers as provisional; the held-out split has not been used.

## 2026-12-22: filters parsed from the question vs taken from the labels

- **Change (one variable: `eval.filters_from`):** record -> question. Config `hybrid_rerank`, dev split.
  Comparisons now search each filing separately (`retrieve.min_per_group` 5) and interleave the hits.
- **Runs:** `record-filters`, `parsed-filters` (uncommitted working tree).

| filters | n | R@1 | R@3 | R@5 | R@10 |
|---|---|---|---|---|---|
| record | 29 | 0.76 | 0.93 | 0.97 | 1.00 |
| question | 31 | 0.58 | 0.87 | 0.90 | 0.94 |

- **Not like for like:** the parsed run includes two comparisons the record run had to skip.
- **Single-filing questions:** same filing as the label on all dev questions but q017, which names no
  year; the parser asks for one, scored here as a miss. The label supplies a year the user did not.
- **Comparisons:** q037, q038, q040 and q043 rank 2 because hits interleave with the earlier year first.
  q041 (Microsoft vs NVIDIA) misses its labelled Item 8 pages within 5 chunks per company, although
  `ask` answered it correctly from other pages holding the same totals.
- **Caveat:** the parser's patterns were written after reading all the question texts, held-out ones
  included, so held-out results will flatter it on question wording.

## 2026-12-23: first answer eval (dev split)

- **Setup:** question -> answer with `configs/hybrid_rerank.yaml`, filters parsed from the question,
  model `openai/gpt-oss-120b` on Groq (reasoning effort low, strict JSON schema), up to 2 attempts
  per question. Uncommitted working tree.
- **Run:** `python -m sec_qa.eval --answers --config configs/hybrid_rerank.yaml --split dev
  --model openai/gpt-oss-120b --label hybrid-rerank-groq-fixed`
  (file `20261223-102912_dev_answers-hybrid-rerank-groq-fixed.json`).
- **Not the configured answer model.** `gemini-3.8-flash` stopped on its free-tier limit of 20
  requests a day after 9 dev questions (`20261223-094448_dev_answers-hybrid-rerank.json`).

| measure | value |
|---|---|
| answerable questions answered | 30 of 31 |
| all gold figures present | 20 of 24 |
| unanswerable questions declined | 5 of 5 |
| median model time per question (rate-limit waits excluded) | 1.5 s |
| mean tokens per question, in / out | 5065 / 243 |

- **Refusal accuracy says little about the model:** only q045 reached it. The parser stopped q047-q050,
  two of them (q048, q050) only because the question names no company or year.
- **Figures missing:** q016 (total headcount given, U.S./international split left out), q017 (no year
  in the question, so it asks for one), q038 (both amounts given, the 21% increase left out), q043
  ($19.1 billion and 17% as quoted from MD&A, not the gold's computed $19,095 million).
- **Two fixes made between the first Groq run and this one:**
  1. The figure check now treats the Unicode hyphens U+2010/U+2011 like "-". The model writes
     "10-K" with them, so "10" was read as an unsupported figure and q040 was withheld. q040 now
     passes.
  2. Groq's `json_validate_failed` (HTTP 400) is retried. It failed q014, q016 and q026 in the first
     run; all three succeeded on the first try in this one, so the retry has not run against Groq.
- **Not measured:** whether cited passages support the claims (LLM judge), faithfulness (RAGAS), and
  cost in money.

## 2026-12-23: first citation accuracy run (LLM judge, dev split)

- **Setup:** `gemini-3.5-flash-lite` judges each sentence against only the passages it cites, giving
  one verdict per citation (supports / partial / no) and whether the passages together support the
  sentence. No Groq fallback, so the answer model never grades itself. Answers are the
  `openai/gpt-oss-120b` run above, replayed from cache to record claims (same scores).
- **Run:** `python -m sec_qa.eval --config configs/hybrid_rerank.yaml --judge
  eval/results/20261223-103843_dev_answers-hybrid-rerank-groq-claims.json`
  (file `20261223-104858_dev_judge-hybrid-rerank-groq-claims.json`; uncommitted working tree).

| measure | value |
|---|---|
| sentences supported by their citations together | 81 of 82 (0.99) |
| citations that support the sentence alone | 89 of 114 (0.78) |
| citations that support part of it | 22 of 114 (0.19) |
| citations that support none of it | 3 of 114 (0.03) |
| planted wrong citations rejected | 10 of 10 |

- **Not yet calibrated:** the 23-citation spot-check sheet has not been filled in, so judge/human
  agreement is unknown.
- **Planted citations are an easy test:** they come from another filing. They show the judge does not
  approve everything, not that it catches a near miss from the same filing.
- **Over-citing:** the three "no" verdicts are in q024, where sentences cite 3-5 similar risk
  passages and one of them does not state the outcome claimed.
- **Unsupported sentence:** q018 sentence 5 says single sourcing "can exacerbate" disruption effects,
  citing a passage that does not say so.
- **Judge behaviour:** it sometimes omits a passage when several are cited; it is then asked once
  more with the passage IDs listed.

## 2026-12-23: judge spot-check (calibration)

- **Human check:** all 23 sampled citations labelled by hand, without the judge's verdicts.
- **Agreement:** exact verdict 21 of 23 (0.91); supports-something versus none 23 of 23.
- **Disagreements:** two (q038, q024), both judge "partial" and human "supports", so on these the judge
  was the stricter of the two.
- **Limit:** the sample has no "no" from either side, so agreement on rejecting a citation is untested.

## 2026-12-23: calculation inputs must run from earlier to later

- **Bug:** q037 listed the 2025 figure before the 2024 one and showed the difference as -12,989.
- **First try:** rejecting reversed inputs. In the eval the model repeated the same order on both
  attempts, so q037 went from answered to unverified.
- **Fix:** `difference` and `percent_change` inputs whose table columns are dated in reverse order are
  swapped before validation. Prose and undated columns are left as the model gave them.


## 2026-12-23: first RAGAS faithfulness run (dev split)

- **Setup:** RAGAS 0.4 `Faithfulness`, judged by `gemini-3.5-flash-lite` through our cached client.
  Context is every passage the answer model was shown, not only the cited ones. Declined questions
  are not scored.
- **Run:** answers `20261223-195021_dev_answers-hybrid-rerank-groq-order.json` (`openai/gpt-oss-120b`),
  results `20261223-195937_dev_faithfulness-hybrid-rerank-groq-order.json`; uncommitted working tree.

| measure | value |
|---|---|
| mean faithfulness over 30 answers | 0.97 |
| answers with every statement supported | 26 of 30 |
| unsupported statements | 6 of 142 |

- **Outside knowledge (q040):** the answer attributes a share-count change to a "stock split". No
  retrieved passage mentions a split, so this breaks the no-memory rule. Validation checks figures
  and citations, not non-numeric facts, and the citation judge counted 81 of 82 sentences supported in
  the previous run of these answers.
- **Likely false negatives (q026):** two verdicts apply "primarily" to each cause separately, while
  the passage says "due primarily to" the whole list.
- **Smaller additions:** q024 adds "loss of customer trust"; q027 calls a provision "partially
  offsetting" the margin increase, wording the passages do not use.
- **Not calibrated:** these verdicts have not been checked by hand beyond the notes above.
- **Operand ordering:** the answer run behind this matches the previous one on answered, unverified
  and gold-figure rates; q037 now shows +12,989.

## 2026-12-24: prompt rule against unstated causes (tried, not kept)

- **Change:** "Give a cause or explanation only if a passage states it; otherwise leave it out."
- **Status:** Groq's daily token limit stopped the run after 13 questions; q040 was not reached.
- **So far:** q012 went from answered to unverified (a repeated figure without its unit).
  Faithfulness was 1.00 on 11 answers, not comparable with 0.97 on 30.
- **Rejected wording:** "...report the figures and say that the passages do not give the reason."
  q001, q004 and q008 went unverified with it, all for a repeated figure without its unit.

### Rerun later the same day: 35 of 36 questions

| measure (dev) | original prompt | with the rule |
|---|---|---|
| answered | 0.97 | 0.87 |
| unverified | 0.00 | 0.10 |
| all gold figures present | 0.83 | 0.70 |
| faithfulness | 0.97 (30 answers) | 0.97 (26 answers) |

- **Newly unverified:** q012, q041, q043 (units, or a computed figure written into the sentence).
- **q040:** "stock split" is gone, but the answer writes "2,494 shares" where the filing means millions,
  and still offers the share count as the reason.
- **Caveat:** any prompt change draws new answers, so part of the difference may be chance.
- **Recommendation:** do not keep the rule.

## 2026-12-24: share counts must carry their scale

- **Change:** validation rejects a share count written without thousand, million or billion when its
  cited passage states a scale. Counts of 1,000,000 or more are treated as written out.
- **Stored answers:** of 364 sentences from earlier runs, 4 are flagged, all the q040 "2,494 shares"
  sentence.
- **Answer eval (dev, original prompt):** q040 goes from answered to unverified, because both attempts
  left a share count without its scale. Answered 0.97 to 0.94, all gold figures present 0.83 to 0.79.
  No other question changed status.
- **Not covered:** a wrong scale. Apple states share counts in thousands under headings that also say
  "in millions", so "million" on an Apple share count would pass.
