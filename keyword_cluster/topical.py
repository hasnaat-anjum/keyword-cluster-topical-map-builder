"""Topical map (hubs, pillar/spoke), internal linking and content calendar."""
from __future__ import annotations

from collections import defaultdict

from .clustering import similarity
from .models import Cluster
from .text import token_set, tokenize


GENERIC_HEADS = {"make", "use", "buy", "steam", "grind", "clean", "whole"}


def _head(cluster: Cluster) -> str:
    tokens = [t for t in tokenize(cluster.name) if t not in GENERIC_HEADS]
    return tokens[0] if tokens else "general"


def build_hubs(clusters: list[Cluster]) -> list[dict]:
    """Group clusters into hubs by shared head token.

    Pillar = highest-priority cluster in the hub; the rest are spokes.
    Hubs are ordered by total volume, spokes by priority.
    """
    groups: dict[str, list[Cluster]] = defaultdict(list)
    for cluster in clusters:
        groups[_head(cluster)].append(cluster)
    hubs = []
    for head, members in groups.items():
        members.sort(key=lambda c: (-c.priority, -c.total_volume, c.name.lower()))
        hubs.append({
            "hub": head,
            "pillar": members[0],
            "spokes": members[1:],
            "total_volume": sum(c.total_volume for c in members),
            "cluster_count": len(members),
        })
    hubs.sort(key=lambda h: (-h["total_volume"], h["hub"]))
    return hubs


def linking_suggestions(hubs: list[dict]) -> list[dict]:
    """Spoke->pillar, pillar->spokes, and best sibling link per spoke."""
    links = []
    for hub in hubs:
        pillar = hub["pillar"]
        for spoke in hub["spokes"]:
            links.append({"from": spoke.name, "to": pillar.name,
                          "anchor": pillar.name, "type": "spoke->pillar"})
            links.append({"from": pillar.name, "to": spoke.name,
                          "anchor": spoke.name, "type": "pillar->spoke"})
        spokes = hub["spokes"]
        for i, spoke in enumerate(spokes):
            best, best_score = None, 0.0
            for j, other in enumerate(spokes):
                if i == j:
                    continue
                score = similarity(token_set(spoke.name), token_set(other.name))
                if score > best_score:
                    best, best_score = other, score
            if best is not None and best_score >= 0.2:
                links.append({"from": spoke.name, "to": best.name,
                              "anchor": best.name, "type": "sibling"})
    return links


def is_quick_win(cluster: Cluster) -> bool:
    return (cluster.avg_difficulty is not None and cluster.avg_difficulty <= 30
            and cluster.total_volume >= 500)


def content_calendar(clusters: list[Cluster], per_week: int = 2,
                     quick_wins_first: bool = False) -> list[dict]:
    """Ordered publishing plan grouped into weeks."""
    per_week = max(1, per_week)
    if quick_wins_first:
        ordered = sorted(clusters, key=lambda c: (
            not is_quick_win(c), -c.priority, -c.total_volume, c.name.lower()))
    else:
        ordered = sorted(clusters, key=lambda c: (
            -c.priority, -c.total_volume, c.name.lower()))
    weeks = []
    for start in range(0, len(ordered), per_week):
        chunk = ordered[start:start + per_week]
        weeks.append({
            "week": start // per_week + 1,
            "items": [{
                "cluster": c.name, "page_type": c.page_type, "slug": c.slug,
                "title_idea": c.title_idea, "priority": c.priority,
                "grade": c.grade, "volume": c.total_volume,
                "quick_win": is_quick_win(c),
            } for c in chunk],
        })
    return weeks
