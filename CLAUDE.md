# CLAUDE.md

## Project: SEC Filings Q&A with Citations

A retrieval-augmented question-answering system over SEC 10-K and 10-Q filings from EDGAR. Users ask questions about revenue, risk factors and segment results. **Every answer must cite the filing, section and page it came from.**

This is a learning project. Primary goals are to learn: (1) chunking long, structured documents, (2) metadata filtering by company and year, and (3) handling tables. Prefer simple, inspectable solutions over clever ones, and keep each pipeline stage independently testable.

## Non-negotiable rules

1. **No citation, no answer.** If retrieved context does not support an answer, respond that the filings provided don't contain it. Never answer from model memory.
2. **Every claim is cited.** A citation = company, form type, fiscal period, section (e.g. "Item 1A. Risk Factors"), and page. Citations must point to passages that were actually retrieved and shown to the model, never invented.
3. **Numbers come from the source text.** Never compute, estimate or round figures silently. If a calculation is needed (e.g. YoY growth), show the inputs, each cited.
4. **Respect EDGAR fair access.** Send a descriptive `User-Agent` (name + email, from env `SEC_USER_AGENT`), stay under 10 requests/second, and cache everything on disk. Never re-download a filing that is already cached.
5. **Never commit raw filings, indexes or API keys.** `data/` and `.env` are gitignored.

## Data

- Source: EDGAR 10-K and 10-Q filings (free, public). Prefer the primary HTML document; also keep filing metadata from the EDGAR submissions API.
- Start small: 3-5 companies, 3 fiscal years, both 10-K and 10-Q. Scale only after the eval harness works.
- Identify filings by **accession number**. Company by **CIK** (zero-padded to 10 digits) plus ticker.
- Fiscal year and fiscal period must be taken from filing metadata (`reportDate`, `fiscalYearEnd`), not guessed from the filing date. Fiscal years don't match calendar years for many companies.

## Suggested stack (defaults, change if there is a reason)

- Python 3.11+, dependency management with `uv` or `pip` + `requirements.txt`
- Fetching/parsing: `requests` or `httpx`, `beautifulsoup4` + `lxml` (consider `edgartools` for metadata)
- Embeddings + vector store: a local store (Chroma or FAISS) so metadata filtering is easy to inspect
- Retrieval: dense + BM25 hybrid is worth trying, with an optional reranker
- Generation and LLM judge: Gemini API (`GEMINI_API_KEY`), with Groq (`GROQ_API_KEY`) as a fallback for generation; model names in `configs/`
- Embeddings run locally (`BAAI/bge-m3`), since 500-800 token chunks exceed 512-token models
- Web UI: Angular (`frontend/`) over a FastAPI backend (`src/sec_qa/api/`)
- Evaluation: `ragas`, `pytest`

## Repository layout

```
.
├── CLAUDE.md
├── README.md
├── pyproject.toml / requirements.txt
├── .env.example            # SEC_USER_AGENT, GEMINI_API_KEY
├── data/                   # gitignored
│   ├── raw/                # downloaded filings, keyed by accession number
│   ├── parsed/             # structured JSON: sections, pages, tables
│   └── index/              # vector store + BM25 index
├── src/sec_qa/
│   ├── ingest/             # EDGAR download + caching
│   ├── parse/              # HTML -> sections, pages, tables
│   ├── chunk/              # chunking strategies
│   ├── index/              # embeddings + vector store
│   ├── retrieve/           # filtering, hybrid search, rerank
│   ├── answer/             # prompt building, generation, citation formatting
│   ├── eval/               # metrics + runners
│   ├── llm/                # Gemini client, response cache, rate limiter
│   └── api/                # FastAPI backend for the web UI
├── frontend/               # Angular app
├── configs/                # YAML run configs
├── eval/
│   ├── questions.jsonl     # hand-labeled set (50-100 questions)
│   └── results/            # per-run outputs, gitignored or dated
└── tests/
```

## Pipeline design

### 1. Parsing
- Filings are long HTML with inconsistent markup. Parse into a hierarchy: **filing > section (Item) > subsection > paragraph/table**.
- Detect Items with regex on headings ("Item 1A", "Item 7", "Item 8", etc.), and be careful of the table of contents, which repeats the same headings. Use the later, body occurrence.
- Key sections: 10-K Item 1 (Business), 1A (Risk Factors), 7 (MD&A), 8 (Financial Statements and Notes, including segment information). 10-Q: Part I Item 1 (Financials), Item 2 (MD&A), Part II Item 1A (Risk Factors).
- **Pages:** EDGAR HTML has no real pages. Derive page boundaries from page-break markers (`<hr>`, `page-break-*` styles) and the printed page number in the footer. Store both `page_printed` (what a reader sees in the filing) and `page_index` (ordinal fallback). Cite the printed page when available.

### 2. Chunking
- Chunk **within section boundaries**, never across Items.
- Split on paragraph/sentence boundaries with a target size (start ~500-800 tokens, ~10% overlap) and keep the heading path as part of chunk context (e.g. `Item 1A > Supply Chain Risks`).
- Risk factors: one chunk per risk factor heading + body where possible.
- Every chunk carries the metadata below. Chunks that span a page break record the start page and end page.
- Chunking parameters must be configurable and logged with each eval run, since chunking is an experiment variable.

### 3. Metadata schema (per chunk)
```
chunk_id, company, ticker, cik, form_type (10-K|10-Q), fiscal_year,
fiscal_period (FY|Q1|Q2|Q3), period_end_date, filing_date, accession_number,
section (e.g. "Item 1A"; 10-Q: "Part I, Item 2"), section_title, heading_path,
page_start, page_end, page_index_start, page_index_end, page_is_printed,
chunk_type (text|table), source_url
```
Table cells and units live in a side file keyed by `chunk_id`.

### 4. Metadata filtering
- Parse company, year and form type from the question (ticker/name lookup + year/quarter extraction) and apply them as **hard filters** before similarity search. If a question names no company or year, say so in the answer or ask for clarification rather than searching everything.
- For comparisons across companies or years, retrieve separately per filter group and merge, so one company can't crowd out the other.

### 5. Tables
- Extract tables separately from prose. Store each as `chunk_type=table` with: a text/markdown rendering for the embedding, the structured cells (JSON) for answering, the caption/header context, and units ("in millions", "in thousands").
- Always keep the unit and period column headers with the table. A number without its unit is a bug.
- Don't split a table across chunks unless it's very large; if split, repeat the header row in each piece.
- Add a short natural-language description line above table chunks (company, period, what the table shows) to help retrieval.

### 6. Answer generation
- Prompt includes only retrieved chunks, each labeled with an ID and its citation fields.
- Model must answer using only those chunks and cite chunk IDs inline; post-process IDs into human-readable citations: `[Apple Inc., 10-K FY2023, Item 7. MD&A, p. 24]`.
- Validate after generation: every cited ID exists in the retrieved set, and every sentence containing a figure has a citation. Fail or regenerate otherwise.
- Output format: short answer first, then supporting detail, then a citation list.

## Evaluation

Evaluation comes first, not last. Build the harness before tuning anything.

**Labeled set:** `eval/questions.jsonl`, 50-100 hand-written questions mixing:
- Revenue and financial figure questions (including table lookups)
- Risk factor questions (qualitative, summarizing)
- Segment results questions
- Cross-year / cross-company comparisons
- A few **unanswerable** questions, where the correct behavior is to decline

Each record:
```json
{"id": "q001", "question": "...", "company": "...", "fiscal_year": 2023, "form_type": "10-K",
 "gold_answer": "...", "gold_chunks": [{"accession": "...", "section": "Item 7", "page": 24}],
 "type": "revenue|risk|segment|compare|unanswerable"}
```

**Metrics:**
1. **Recall@k** (k = 1, 3, 5, 10): does the top-k retrieval include a gold passage? Match on accession + section + page range, not exact chunk text, so it survives re-chunking.
2. **Citation accuracy:** for each citation in an answer, does the cited passage actually support the claim? Score with an LLM judge, spot-check ~20% by hand to calibrate the judge, and report agreement.
3. **Faithfulness:** RAGAS `faithfulness`, run on (question, answer, retrieved contexts). Also report answer relevancy/context precision if cheap.
4. Also track: refusal accuracy on unanswerable questions, latency, and cost per question.

**Rules for experiments:**
- Change one variable at a time (chunk size, overlap, filter on/off, hybrid vs dense, reranker).
- Every run writes a results file with git SHA, config, and metrics. Keep a short running log of findings in `docs/experiments.md`.
- Don't tune on the whole labeled set. Hold out ~20% for final reporting.

## Commands

Fill in once the code exists; keep these names stable.

```bash
python -m sec_qa.ingest --tickers AAPL MSFT --years 2021-2023   # download + cache filings
python -m sec_qa.parse --all                                    # parse to structured JSON
python -m sec_qa.index --rebuild                                # chunk, embed, build index
python -m sec_qa.ask "What were Apple's iPhone net sales in fiscal 2023?"
python -m sec_qa.eval --config configs/baseline.yaml            # run full eval
pytest -q                                                       # unit tests
```

## Code conventions

- Type hints on public functions; `ruff` for lint/format; `pytest` for tests.
- Pure functions for parsing and chunking so they can be tested on saved HTML fixtures. Keep 2-3 small real filing excerpts in `tests/fixtures/`.
- Config in YAML/dataclasses, not scattered constants. No magic numbers in pipeline code.
- Log which filters and how many chunks were used for each query.
- Secrets only from environment variables.

## Testing priorities

- Parser: Items are detected in the body, not the table of contents; page numbers are correct on known fixtures.
- Chunker: no chunk crosses an Item boundary; tables keep headers and units.
- Retrieval: filter by company/year never leaks other companies or years.
- Answering: a question with no supporting context returns a refusal; every citation resolves to a retrieved chunk.

## Working with Claude on this repo

- Read this file first; ask before changing the metadata schema or citation format, since the eval set depends on them.
- When adding a feature, add or update a test and say how it affects eval metrics.
- Prefer small, reviewable changes. Don't refactor unrelated code.
- If a filing parses badly, add a fixture and a test rather than special-casing silently.
- When unsure whether a number or section is correct, check the raw filing text rather than guessing.

## Known pitfalls

- Table of contents duplicates Item headings, which causes false section boundaries.
- Amended filings (10-K/A) and duplicate filings for the same period; decide on a policy (default: use original, ignore amendments) and record it.
- Units differ ("in millions" vs "in thousands"), and fiscal year naming differs by company.
- Inline XBRL tags can pollute extracted text; strip tags but keep the visible text.
- Risk factors are often near-identical year to year, so metadata filters on year matter.
- 10-Q filings don't repeat all 10-K sections. Missing Items are expected, not errors.

## Out of scope (for now)

Other form types (8-K, proxy statements, S-1), real-time filings, investment advice, and any use of data outside the indexed filings.
