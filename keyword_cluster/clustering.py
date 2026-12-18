"""Intent-aware semantic clustering.

Similarity is IDF-weighted token overlap (Jaccard + containment) with a
head-term bonus, so rare topical words (clean, grinder) outweigh words that
appear in half the list (coffee, machine). Clustering is greedy leader
clustering seeded by the highest-volume keywords — fully deterministic for
the same input, which matters when you diff two runs.

Intent guard (default ON): keywords of different search intent never merge.
"best espresso machine" (commercial) and "how to clean an espresso machine"
(informational) are different pages, however similar the wording. Free
wording-only groupers get this wrong; that is the gap this tool fills.
"""
from __future__ import annotations

import math
from collections import Counter

from .models import Cluster, Keyword
from .text import token_set, tokenize

DEFAULT_THRESHOLD = 0.40


def idf_weights(keywords: list[Keyword]) -> dict[str, float]:
    df: Counter = Counter()
    for kw in keywords:
        df.update(token_set(kw.text))
    n = max(len(keywords), 1)
    return {tok: math.log((n + 1) / (count + 1)) + 1.0 for tok, count in df.items()}


def similarity(a: set[str], b: set[str], weights: dict[str, float] | None = None,
               head_a: str = "", head_b: str = "") -> float:
    """Weighted Jaccard/containment blend in [0, 1], plus head-term bonus."""
    if not a or not b:
        return 0.0
    w = weights or {}
    weight = lambda toks: sum(w.get(t, 1.0) for t in toks)  # noqa: E731
    inter, union = a & b, a | b
    if not inter:
        return 0.0
    jaccard = weight(inter) / weight(union)
    containment = weight(inter) / min(weight(a), weight(b))
    score = 0.65 * jaccard + 0.35 * containment
    # Penalise lopsided sizes so a one-word seed cannot swallow a topic.
    score *= (min(len(a), len(b)) / max(len(a), len(b))) ** 0.5
    if head_a and head_a == head_b:
        score += 0.08
    return min(score, 1.0)


def _head_token(text: str) -> str:
    tokens = tokenize(text)
    return tokens[0] if tokens else ""


def cluster_keywords(keywords: list[Keyword], threshold: float = DEFAULT_THRESHOLD,
                     allow_mixed_intent: bool = False) -> list[Cluster]:
    """Group keywords into page-level clusters, highest volume first."""
    weights = idf_weights(keywords)
    # Deterministic seed order: volume desc, then alphabetical.
    ordered = sorted(keywords, key=lambda k: (-k.volume, k.normalized))
    seeds: list[dict] = []  # {keyword, tokens, head, members}
    for kw in ordered:
        tokens, head = token_set(kw.text), _head_token(kw.text)
        best, best_score = None, 0.0
        for seed in seeds:
            if not allow_mixed_intent and seed["keyword"].intent != kw.intent:
                continue  # intent guard: different intent = different page
            score = similarity(tokens, seed["tokens"], weights, head, seed["head"])
            if score > best_score:
                best, best_score = seed, score
        if best is not None and best_score >= threshold:
            best["members"].append(kw)
        else:
            seeds.append({"keyword": kw, "tokens": tokens, "head": head,
                          "members": [kw]})
    clusters = []
    for index, seed in enumerate(seeds, start=1):
        members = sorted(seed["members"], key=lambda k: (-k.volume, k.normalized))
        clusters.append(Cluster(id=index, name=members[0].text, keywords=members))
    return clusters
