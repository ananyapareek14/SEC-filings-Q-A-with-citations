"""`python -m sec_qa.parse --all` writes data/parsed/<accession>.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sec_qa.config import ROOT, load_config
from sec_qa.parse.filing import parse_filing

KEY_SECTIONS = {
    "10-K": ["Item 1", "Item 1A", "Item 7", "Item 8"],
    "10-Q": ["Part I, Item 1", "Part I, Item 2", "Part II, Item 1A"],
}


def report(meta: dict, parsed: dict) -> str:
    blocks = [b for s in parsed["sections"] for b in s["blocks"]]
    tables = [b for b in blocks if b["type"] == "table"]
    money = [t for t in tables if "$" in t["text"]]
    sizes = {s["section"]: len(s["blocks"]) for s in parsed["sections"]}
    missing = [n for n in KEY_SECTIONS[meta["form_type"]] if n not in sizes]
    numbered = sum(1 for p in parsed["pages"] if p["printed"])
    return (
        f"{meta['ticker']:5} {meta['form_type']:5} FY{meta['fiscal_year']} {meta['fiscal_period']}"
        f"  pages {len(parsed['pages']):3} ({numbered:3} numbered)"
        f"  blocks {len(blocks):4}  tables {len(tables):3}"
        f"  $ tables without units {sum(1 for t in money if not t['table']['units']):2}"
        + (f"  MISSING {missing}" if missing else "")
    )


def parse_one(folder: Path, out_dir: Path) -> str:
    meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    html = (folder / "primary.htm").read_text(encoding="utf-8", errors="replace")
    parsed = parse_filing(html, meta["form_type"])
    out = {"metadata": meta, **parsed}
    path = out_dir / f"{meta['accession_number']}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return report(meta, parsed)


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse cached filings into structured JSON.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--all", action="store_true")
    group.add_argument("--accession", nargs="+")
    args = parser.parse_args()

    raw = ROOT / load_config().ingest.data_dir
    out_dir = raw.parent / "parsed"
    out_dir.mkdir(parents=True, exist_ok=True)
    folders = (
        sorted(p.parent for p in raw.glob("*/metadata.json"))
        if args.all
        else [raw / a for a in args.accession]
    )
    for folder in folders:
        print(parse_one(folder, out_dir))


if __name__ == "__main__":
    main()
