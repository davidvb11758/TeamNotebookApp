"""Spell-check helper for coach prompt text entry."""

from __future__ import annotations

import re
from functools import lru_cache

from spellchecker import SpellChecker

# Strip URLs so file IDs / query strings are not flagged
_URL_RE = re.compile(r"https?://[^\s)]+", re.IGNORECASE)
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z']*[A-Za-z]|[A-Za-z]")

# Terms common in coaching / sports that English dictionaries often miss
_EXTRA_WORDS = {
    "youtube",
    "minions",  # example video titles
    "pdf",
    "url",
    "doc",
    "docs",
    "warmup",
    "warmups",
    "cooldown",
    "cooldowns",
    "scrimmage",
    "scrimmages",
    "drillwork",
    "ballhandling",
    "rebounding",
    "teammate",
    "teammates",
    "midcourt",
    "backcourt",
    "fullcourt",
    "boxout",
    "boxouts",
    "dribble",
    "dribbles",
    "dribbling",
    "layup",
    "layups",
    "freethrow",
    "freethrows",
    "jumpshot",
    "jumpshots",
    "threept",
    "3pt",
}


@lru_cache(maxsize=1)
def _spellchecker() -> SpellChecker:
    checker = SpellChecker(distance=1)
    checker.word_frequency.load_words(_EXTRA_WORDS)
    return checker


def find_misspellings(text: str, *, max_suggestions: int = 3) -> list[tuple[str, list[str]]]:
    """
    Return unique misspelled words with suggested corrections.

    Skips URLs, very short tokens, and words already in the dictionary /
    extra coaching vocabulary.
    """
    if not text or not text.strip():
        return []

    cleaned = _URL_RE.sub(" ", text)
    tokens = _WORD_RE.findall(cleaned)
    # Preserve first-seen casing for display; check lowercase
    seen: set[str] = set()
    ordered: list[str] = []
    for token in tokens:
        key = token.lower()
        if len(key) < 3:
            continue
        if key in seen:
            continue
        seen.add(key)
        ordered.append(token)

    checker = _spellchecker()
    unknown = checker.unknown(t.lower() for t in ordered)
    results: list[tuple[str, list[str]]] = []
    for token in ordered:
        lower = token.lower()
        if lower not in unknown:
            continue
        candidates = checker.candidates(lower) or set()
        # Prefer the single best correction first, then other candidates
        ranked: list[str] = []
        best = checker.correction(lower)
        if best and best != lower:
            ranked.append(best)
        for c in sorted(candidates):
            if c != lower and c not in ranked:
                ranked.append(c)
            if len(ranked) >= max_suggestions:
                break
        results.append((token, ranked[:max_suggestions]))
    return results
