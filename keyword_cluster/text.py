"""Tokenisation, stemming-lite and synonym normalisation.

Deliberately small and explainable: every transformation here can be
inspected and extended, unlike a black-box embedding model.
"""
from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "for", "of", "to", "in", "on", "with", "and", "or",
    "is", "are", "do", "does", "can", "i", "you", "my", "your", "at", "by",
    "from", "it", "its", "be", "as", "that", "this",
}

# Intent/question words carry no topical meaning for clustering, so they are
# dropped from token sets (intent is handled separately, see intent.py).
INTENT_TOKENS = {
    "how", "what", "why", "when", "where", "which", "who", "best", "top",
    "buy", "cheap", "price", "prices", "review", "reviews", "vs", "versus",
    "guide", "tutorial", "tips", "near", "me", "online", "deal", "deals",
    "difference", "between", "recipe", "chart",
}

# Small, sensible synonym map: variant -> canonical form.
SYNONYMS = {
    "affordable": "cheap",
    "inexpensive": "cheap",
    "budget": "cheap",
    "purchase": "buy",
    "pricing": "price",
    "cost": "price",
    "costs": "price",
    "versus": "vs",
    "maker": "machine",
    "makers": "machine",
    "setup": "set",
    "setups": "set",
    "comparison": "compare",
    "comparisons": "compare",
    "alternative": "alternatives",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def stem(word: str) -> str:
    """Very light suffix stripping; conservative to avoid false merges."""
    if len(word) <= 3 or word.isdigit():
        return word
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"          # accessories -> accessory
    if word.endswith("ing") and len(word) > 5:
        base = word[:-3]
        if len(base) >= 2 and base[-1] == base[-2]:
            base = base[:-1]            # gridding -> grid (doubled letter)
        return base                     # cleaning -> clean
    if word.endswith("ed") and len(word) > 4:
        return word[:-2]                # roasted -> roast
    if word.endswith(("sses", "xes", "zes", "ches", "shes")) and len(word) > 4:
        return word[:-2]                # boxes -> box, watches -> watch
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]                # beans -> bean, machines -> machine
    return word


def normalize_token(word: str) -> str:
    word = SYNONYMS.get(word, word)
    word = stem(word)
    return SYNONYMS.get(word, word)


def tokenize(text: str, *, content_only: bool = True) -> list[str]:
    """Lowercase tokens; by default stopwords/intent words are removed."""
    tokens = []
    for raw in _TOKEN_RE.findall(text.lower()):
        if content_only and (raw in STOPWORDS or raw in INTENT_TOKENS):
            continue
        tokens.append(normalize_token(raw))
    return tokens


def token_set(text: str) -> set[str]:
    return set(tokenize(text))


def slugify(text: str) -> str:
    """URL slug from a phrase, e.g. 'Best Espresso Machine!' -> best-espresso-machine."""
    parts = _TOKEN_RE.findall(text.lower())
    return "-".join(parts) if parts else "untitled"
