"""Cluster analysis: naming, page type, slug, title, priority score,
cannibalization and near-duplicate detection."""
from __future__ import annotations

import math
from collections import Counter

from .clustering import idf_weights, similarity
from .models import Cluster
from .text import slugify, token_set

INTENT_VALUE = {"transactional": 6.0, "commercial": 5.0, "local": 5.0,
                "navigational": 2.0, "informational": 2.0}


def recommend_page_type(cluster: Cluster) -> str:
    text = " ".join(k.normalized for k in cluster.keywords)
    intent = cluster.dominant_intent
    if intent == "local":
        return "Local landing page"
    if any(w in text for w in (" vs ", "versus", "alternative", "review")):
        return "Comparison page"
    if intent == "transactional":
        return "Product page"
    if intent == "commercial":
        return "Category / buying guide"
    if intent == "navigational":
        return "Category / buying guide"
    if cluster.is_singleton and cluster.keywords[0].normalized.split()[0] in {
            "what", "why", "when", "where", "who", "which"}:
        return "FAQ page"
    return "Pillar guide"


def title_idea(cluster: Cluster) -> str:
    name = cluster.name.strip()
    titled = name[:1].upper() + name[1:] if name else "Untitled"
    suffix = {
        "Pillar guide": ": The Complete Guide",
        "Comparison page": ": Compared & Reviewed",
        "Category / buying guide": ": Top Picks & Buying Advice",
        "Product page": " — Prices & Where to Buy",
        "Local landing page": " Near You",
        "FAQ page": "? Answered",
    }.get(cluster.page_type, "")
    # Avoid doubling a suffix the keyword already implies.
    if suffix and suffix.strip(": —?").split()[0].lower() in titled.lower():
        return titled
    return titled + suffix


def priority_score(cluster: Cluster) -> float:
    """0-100: volume (log, 40) + easy difficulty (25) + value (20) + size (15)."""
    volume_pts = min(40.0, math.log10(cluster.total_volume + 1) * 10.0)
    difficulty = cluster.avg_difficulty if cluster.avg_difficulty is not None else 50.0
    difficulty_pts = max(0.0, (100.0 - difficulty)) / 100.0 * 25.0
    cpc_pts = min(14.0, (cluster.avg_cpc or 0.0) * 4.0)
    value_pts = min(20.0, cpc_pts + INTENT_VALUE.get(cluster.dominant_intent, 2.0))
    size_pts = min(15.0, cluster.size / 8.0 * 15.0)
    return round(min(100.0, volume_pts + difficulty_pts + value_pts + size_pts), 1)


def grade_for(score: float) -> str:
    for cutoff, grade in ((75, "A"), (60, "B"), (45, "C"), (30, "D")):
        if score >= cutoff:
            return grade
    return "F"


def analyse_cluster(cluster: Cluster) -> Cluster:
    kws = cluster.keywords
    cluster.name = max(kws, key=lambda k: (k.volume, k.normalized)).text if kws else ""
    cluster.total_volume = sum(k.volume for k in kws)
    diffs = [k.difficulty for k in kws if k.difficulty is not None]
    cpcs = [k.cpc for k in kws if k.cpc is not None]
    cluster.avg_difficulty = round(sum(diffs) / len(diffs), 1) if diffs else None
    cluster.avg_cpc = round(sum(cpcs) / len(cpcs), 2) if cpcs else None
    mix = Counter(k.intent for k in kws)
    cluster.intent_mix = dict(sorted(mix.items()))
    cluster.dominant_intent = mix.most_common(1)[0][0] if mix else "informational"
    cluster.page_type = recommend_page_type(cluster)
    cluster.slug = slugify(cluster.name)
    cluster.title_idea = title_idea(cluster)
    cluster.priority = priority_score(cluster)
    cluster.grade = grade_for(cluster.priority)
    # Cannibalization: 2+ distinct ranking URLs fighting for one cluster.
    urls = sorted({k.url for k in kws if k.url})
    cluster.cannibalization = (
        [{"type": "multiple_urls", "urls": urls,
          "message": f"{len(urls)} URLs rank for this cluster — consolidate to one page."}]
        if len(urls) >= 2 else [])
    return cluster


def analyse_all(clusters: list[Cluster]) -> list[Cluster]:
    for cluster in clusters:
        analyse_cluster(cluster)
    _flag_near_duplicates(clusters)
    # Stable, useful order: priority desc, then volume, then name.
    clusters.sort(key=lambda c: (-c.priority, -c.total_volume, c.name.lower()))
    for index, cluster in enumerate(clusters, start=1):
        cluster.id = index
    return clusters


def _flag_near_duplicates(clusters: list[Cluster], cutoff: float = 0.85) -> None:
    """Near-identical keywords split across clusters (often by intent guard)."""
    all_kws = [k for c in clusters for k in c.keywords]
    weights = idf_weights(all_kws)
    owner = {k.normalized: c for c in clusters for k in c.keywords}
    for cluster in clusters:
        cluster.near_duplicates = []
    seen_pairs = set()
    for i, a in enumerate(all_kws):
        for b in all_kws[i + 1:]:
            ca, cb = owner[a.normalized], owner[b.normalized]
            if ca is cb:
                continue
            score = similarity(token_set(a.text), token_set(b.text), weights)
            pair = tuple(sorted((a.normalized, b.normalized)))
            if score >= cutoff and pair not in seen_pairs:
                seen_pairs.add(pair)
                note = (f"'{a.text}' vs '{b.text}' (similarity {score:.2f}) "
                        f"sit in different clusters — check they need separate pages.")
                ca.near_duplicates.append(note)
                cb.near_duplicates.append(note)
