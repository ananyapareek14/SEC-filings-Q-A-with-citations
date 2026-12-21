"""Flatten filing HTML into an ordered list of text and table blocks, grouped by page."""

from __future__ import annotations

import re
import warnings
from dataclasses import dataclass

from bs4 import BeautifulSoup, Comment, NavigableString, Tag, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

BLOCK_TAGS = {"div", "p", "table", "ul", "ol", "li", "hr", "h1", "h2", "h3", "h4", "h5", "h6"}
SKIP_TAGS = {"script", "style", "ix:header", "head", "title"}
BOLD = re.compile(r"font-weight:\s*(bold|[6-9]00)")
ITALIC = re.compile(r"font-style:\s*italic")
HIDDEN = re.compile(r"display:\s*none")
BULLETS = {"•", "●", "▪", "◦", "·"}
PAGE_BREAK = re.compile(r"(page-break-(before|after)|break-(before|after)):\s*(always|page)")


@dataclass
class RawBlock:
    page_index: int
    text: str
    bold: bool = False
    italic: bool = False
    table: Tag | None = None


def clean(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").replace("\u200b", "").split())


def _is_hidden(tag: Tag) -> bool:
    return tag.name in SKIP_TAGS or bool(HIDDEN.search(tag.get("style", "")))


def visible_text(tag: Tag) -> str:
    """Concatenate without separators, so words split across spans stay whole."""
    parts: list[str] = []
    for child in tag.children:
        if isinstance(child, Comment):
            continue
        if isinstance(child, NavigableString):
            parts.append(str(child))
        elif child.name == "br":
            parts.append(" ")
        elif not _is_hidden(child):
            parts.append(visible_text(child))
    return "".join(parts)


def _emphasis(tag: Tag) -> tuple[bool, bool]:
    """Whether all visible text in the block is bold / italic."""
    bold = italic = True
    seen = False
    for string in tag.find_all(string=True):
        if not clean(string):
            continue
        seen = True
        styles = ""
        for parent in string.parents:
            styles += parent.get("style", "") + ";"
            if parent is tag:
                break
        bold = bold and bool(BOLD.search(styles))
        italic = italic and bool(ITALIC.search(styles))
    return seen and bold, seen and italic


def extract_blocks(html: str) -> list[RawBlock]:
    soup = BeautifulSoup(html, "lxml")
    blocks: list[RawBlock] = []
    page = 0

    def emit(text: str, **extra) -> None:
        if (text := clean(text)) and text not in BULLETS:
            blocks.append(RawBlock(page, text, **extra))

    def walk(node: Tag) -> None:
        nonlocal page
        inline: list[str] = []  # loose text between block children
        for child in node.children:
            if isinstance(child, Comment):
                continue
            if isinstance(child, NavigableString):
                inline.append(str(child))
                continue
            if _is_hidden(child):
                continue
            is_block = child.name in BLOCK_TAGS
            has_blocks = child.find(BLOCK_TAGS) is not None
            if not is_block and not has_blocks:
                inline.append(visible_text(child))
                continue
            emit("".join(inline))
            inline = []
            style = child.get("style", "")
            breaks = PAGE_BREAK.search(style)
            if breaks and breaks.group(2 if breaks.group(2) else 3) == "before":
                page += 1
            if child.name == "table":
                emit(visible_text(child), table=child)
            elif has_blocks:
                walk(child)
            elif child.name != "hr":
                bold, italic = _emphasis(child)
                emit(visible_text(child), bold=bold, italic=italic)
            if breaks and "before" not in breaks.group(0):
                page += 1
        emit("".join(inline))

    walk(soup.body or soup)
    return blocks
