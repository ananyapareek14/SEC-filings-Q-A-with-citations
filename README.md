# SEC Filings Q&A with Citations

Answers questions about 10-K and 10-Q filings and cites the filing, section and page.
See `CLAUDE.md` for the rules and design.

## Setup

```bash
python -m venv .venv && .venv/Scripts/activate
pip install torch --index-url https://download.pytorch.org/whl/cu126   # NVIDIA GPU
pip install -e ".[dev]"
cp .env.example .env        # then fill in SEC_USER_AGENT and GEMINI_API_KEY
```

## Pipeline so far

```bash
python -m sec_qa.ingest --tickers AAPL MSFT NVDA --years 2024-2026
python -m sec_qa.parse --all
python -m sec_qa.chunk --all     # data/chunks/, settings under `chunk` in configs/
pytest -q
```

**Fallback model:** with `GROQ_API_KEY` in `.env`, a question Gemini cannot take (overloaded or out
of quota) goes to Groq (`llm.fallback_model`). That sends the question and the retrieved passages
to Groq. `--model openai/gpt-oss-120b` uses Groq only.

## Evaluation

```bash
python -m sec_qa.eval --config configs/hybrid_rerank.yaml             # retrieval
python -m sec_qa.eval --config configs/hybrid_rerank.yaml --answers   # generated answers
python -m sec_qa.eval --judge eval/results/<answers file>.json        # citation accuracy
python -m sec_qa.eval --agreement eval/results/<judge file>.json      # judge vs your spot-check
python -m sec_qa.eval --faithfulness eval/results/<answers file>.json # RAGAS faithfulness
```

Faithfulness needs RAGAS: `pip install -e ".[eval]"`.

The judge writes `<judge file>.spotcheck.md` next to its results. Fill in the `verdict:` lines,
then run `--agreement`.

## Decisions that affect citations

- **Amendments** (10-K/A, 10-Q/A) are ignored. The original filing is used.
- **Fiscal year and period** come from the filing's own XBRL tags.
- **Pages** are split at `<hr>` page breaks. The printed footer number is cited when there is one.
- **NVIDIA's 10-K** prints its financial statements under Item 15, with Item 8 only pointing there.
  They are labelled Item 8, from the auditor's report up to the Exhibit Index.
- **Units** stated once above several tables apply to each table that follows, until prose intervenes.

## Asking a question

```bash
python -m sec_qa.ask "What were Apple's iPhone net sales in fiscal 2025?"
```

The company and fiscal year must be in the question; a quarter (or "10-Q") searches quarterly
filings. Every sentence is checked against the
retrieved passages (citations, figures, calculation inputs and units); an answer that fails the
check is regenerated once and then withheld. Calculations are done in code, not by the model.
