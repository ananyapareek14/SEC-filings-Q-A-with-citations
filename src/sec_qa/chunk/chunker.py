"""Turn one parsed filing into chunks that never cross an Item boundary."""

from __future__ import annotations

from sec_qa.chunk.prose import Group, Unit, merge_small, pack, render, split_text
from sec_qa.chunk.tables import split_rows, table_text, trim_caption
from sec_qa.chunk.tokens import TokenCounter
from sec_qa.config import ChunkConfig

FILING_FIELDS = (
    "company",
    "ticker",
    "cik",
    "form_type",
    "fiscal_year",
    "fiscal_period",
    "period_end_date",
    "filing_date",
    "accession_number",
    "source_url",
)


def _rank(heading: dict) -> int:
    """All caps outranks bold, which outranks italic."""
    return 0 if heading["text"].isupper() else heading["level"]


def _pages(indexes: list[int], printed: dict[int, str | None]) -> dict:
    first, last = min(indexes), max(indexes)
    is_printed = bool(printed.get(first) and printed.get(last))
    return {
        "page_start": int(printed[first]) if is_printed else first + 1,
        "page_end": int(printed[last]) if is_printed else last + 1,
        "page_index_start": first,
        "page_index_end": last,
        "page_is_printed": is_printed,
    }


def _describe(meta: dict, section: dict, path: list[str]) -> str:
    about = path[-1] if len(path) > 1 else section["title"]
    return (
        f"Table from {meta['company']} {meta['form_type']} for fiscal {meta['fiscal_year']} "
        f"{meta['fiscal_period']} (period ended {meta['period_end_date']}), "
        f"{section['section']}: {about}"
    )


def chunk_section(section: dict, meta: dict, cfg: ChunkConfig, count: TokenCounter) -> list[dict]:
    """Chunks in reading order of their first block, without ids or filing metadata."""
    groups: list[Group] = []
    ordered: list[tuple[int, dict]] = []  # (first block number, chunk)
    stack: list[tuple[int, str]] = []  # open headings as (rank, text)
    group = Group([section["section"]])
    after_heading = False

    for number, block in enumerate(section["blocks"]):
        if block["type"] == "heading":
            if group.has_body:
                groups.append(group)
                group = Group([])
            # Headings with nothing between them nest; otherwise a heading closes its peers.
            rank = _rank(block)
            if not after_heading:
                following = section["blocks"][number + 1 : number + 2]
                starts_run = any(b["type"] == "heading" and _rank(b) == rank for b in following)
                peers = [i for i, h in enumerate(stack) if h[0] == rank]
                if len(peers) > 1 and not starts_run:
                    # A category and its first item look alike: replace only the item.
                    stack = stack[: peers[-1]]
                else:
                    stack = [h for h in stack if h[0] < rank]
            stack.append((rank, block["text"]))
            group.path = [section["section"], *(text for _, text in stack)]
            after_heading = True
        else:
            after_heading = False
        if block["type"] == "table":
            path = group.path
            description = _describe(meta, section, path)
            caption = trim_caption(block["table"]["caption"], cfg.caption_tokens, count)
            table = {**block["table"], "caption": caption}
            # The lines above the rows count towards the chunk size too.
            header = count(table_text({**table, "rows": [], "columns": []}, description))
            for piece in split_rows(table, cfg.max_tokens - header, count):
                chunk = {
                    "chunk_type": "table",
                    "text": table_text(piece, description),
                    "path": path,
                    "pages": [block["page"]],
                    "table": piece,
                }
                ordered.append((number, chunk))
            continue
        if count(block["text"]) <= cfg.max_tokens:
            texts = [block["text"]]
        else:
            texts = split_text(block["text"], cfg.max_tokens, count)
        group.units += [Unit(t, block["page"], count(t), number) for t in texts]
        group.has_body |= block["type"] == "paragraph"
    if group.units:
        groups.append(group)

    # Risk factors keep one heading per chunk; elsewhere, fragments are combined.
    min_tokens = 0 if section["section"] in cfg.one_heading_sections else cfg.min_tokens
    for merged in merge_small(groups, min_tokens):
        for units in pack(merged.units, cfg.max_tokens, cfg.overlap_tokens):
            chunk = {
                "chunk_type": "text",
                "text": render(units),
                "path": merged.path,
                "pages": [u.page for u in units],
            }
            ordered.append((units[0].block, chunk))
    return [chunk for _, chunk in sorted(ordered, key=lambda pair: pair[0])]


def chunk_filing(parsed: dict, cfg: ChunkConfig, count: TokenCounter) -> tuple[list[dict], dict]:
    """Return (chunks, {chunk_id: structured table})."""
    meta = parsed["metadata"]
    printed = {p["index"]: p["printed"] for p in parsed["pages"]}
    chunks: list[dict] = []
    tables: dict[str, dict] = {}
    for section in parsed["sections"]:
        if section["section"] in cfg.skip_sections:
            continue
        for draft in chunk_section(section, meta, cfg, count):
            chunk_id = f"{meta['accession_number']}-{len(chunks) + 1:04d}"
            if "table" in draft:
                tables[chunk_id] = draft["table"]
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    **{name: meta[name] for name in FILING_FIELDS},
                    "section": section["section"],
                    "section_title": section["title"],
                    "heading_path": " > ".join(draft["path"]),
                    **_pages(draft["pages"], printed),
                    "chunk_type": draft["chunk_type"],
                    "text": draft["text"],
                }
            )
    return chunks, tables
