"""Parse coach prompt text for clickable link markup.

Supported syntax (can appear anywhere in a paragraph):

    "Link label" (https://example.com/...)
    [Link label](https://example.com/...)

Example:

    Watch the following video on "Minions" (https://www.youtube.com/watch?v=zY6BPaYmmu0).

becomes: Watch the following video on Minions.
with Minions hyperlinked to the YouTube URL.

Works with YouTube, Google Drive files (images, PDFs), and any https URL.
Curly/smart quotes from Word or Google Docs paste are accepted.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Normalize fancy quotes / dashes often pasted from Docs/Word
_QUOTE_FIXES = str.maketrans(
    {
        "\u201c": '"',  # “
        "\u201d": '"',  # ”
        "\u2018": "'",  # ‘
        "\u2019": "'",  # ’
        "\u00ab": '"',  # «
        "\u00bb": '"',  # »
        "\u2013": "-",  # –
        "\u2014": "-",  # —
    }
)

# "Label text" (https://...)
LINK_QUOTED = re.compile(
    r'"([^"]+)"\s*\(\s*(https?://[^)\s]+)\s*\)',
    re.IGNORECASE,
)

# [Label text](https://...)
LINK_MARKDOWN = re.compile(
    r"\[([^\]]+)\]\(\s*(https?://[^)\s]+)\s*\)",
    re.IGNORECASE,
)

# Google Drive / Docs file id extractors
_DRIVE_FILE_ID = re.compile(
    r"(?:drive|docs)\.google\.com/(?:file/d/|open\?id=|uc\?.*?id=|document/d/|"
    r"spreadsheets/d/|presentation/d/|drawings/d/)([a-zA-Z0-9_-]+)",
    re.IGNORECASE,
)
_DRIVE_ID_QUERY = re.compile(r"[?&]id=([a-zA-Z0-9_-]+)", re.IGNORECASE)


@dataclass(frozen=True)
class LinkSpan:
    """Character range [start, end) within the cleaned prompt text (Python str indices)."""

    start: int
    end: int
    url: str
    label: str


@dataclass(frozen=True)
class ParsedPrompt:
    text: str
    links: list[LinkSpan]

    @property
    def link_count(self) -> int:
        return len(self.links)


def normalize_prompt(prompt: str) -> str:
    """Normalize smart quotes and whitespace so link markup matches reliably."""
    return prompt.translate(_QUOTE_FIXES).strip()


def parse_prompt_links(prompt: str) -> ParsedPrompt:
    """
    Convert link markup into plain text + link spans.

    The URL is removed from the visible text; the label remains and is recorded
    as a hyperlink target.
    """
    source = normalize_prompt(prompt)
    # Find all matches from both patterns, apply left-to-right without overlap
    matches: list[re.Match[str]] = []
    for pattern in (LINK_QUOTED, LINK_MARKDOWN):
        matches.extend(pattern.finditer(source))
    matches.sort(key=lambda m: m.start())

    out: list[str] = []
    links: list[LinkSpan] = []
    cursor = 0
    out_len = 0

    for match in matches:
        if match.start() < cursor:
            continue  # overlapping / already consumed

        before = source[cursor : match.start()]
        out.append(before)
        out_len += len(before)

        label = match.group(1).strip()
        url = match.group(2).rstrip(".,;")
        if not label or not url:
            # Keep original text if degenerate
            out.append(match.group(0))
            out_len += len(match.group(0))
            cursor = match.end()
            continue

        start = out_len
        out.append(label)
        out_len += len(label)
        links.append(LinkSpan(start=start, end=out_len, url=url, label=label))
        cursor = match.end()

    out.append(source[cursor:])
    return ParsedPrompt(text="".join(out), links=links)


def extract_drive_file_ids(urls: list[str]) -> list[str]:
    """Return unique Google Drive/Docs file IDs found in the given URLs."""
    found: list[str] = []
    seen: set[str] = set()
    for url in urls:
        file_id = None
        m = _DRIVE_FILE_ID.search(url)
        if m:
            file_id = m.group(1)
        else:
            m2 = _DRIVE_ID_QUERY.search(url)
            if m2 and "drive.google.com" in url.lower():
                file_id = m2.group(1)
        if file_id and file_id not in seen:
            seen.add(file_id)
            found.append(file_id)
    return found
