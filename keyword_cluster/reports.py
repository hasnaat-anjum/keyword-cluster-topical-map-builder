"""Report renderers: terminal, Markdown, JSON, CSV and self-contained HTML."""
from __future__ import annotations

import csv
import html
import io
import json

from .models import Cluster
from .topical import build_hubs, content_calendar, is_quick_win, linking_suggestions


def summarize(clusters: list[Cluster], stats: dict | None = None) -> dict:
    hubs = build_hubs(clusters)
    return {
        "keywords": sum(c.size for c in clusters),
        "clusters": len(clusters),
        "hubs": len(hubs),
        "total_volume": sum(c.total_volume for c in clusters),
        "singletons": sum(1 for c in clusters if c.is_singleton),
        "cannibalization_flags": sum(len(c.cannibalization) for c in clusters),
        "near_duplicate_flags": sum(len(c.near_duplicates) for c in clusters),
        "quick_wins": sum(1 for c in clusters if is_quick_win(c)),
        "top_cluster": clusters[0].name if clusters else "",
        "import": stats or {},
    }


def _fmt(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, float) and value == int(value):
        return f"{int(value):,}"
    return f"{value:,}" if isinstance(value, (int, float)) else str(value)


def terminal_report(clusters, stats=None, per_week=2, quick_wins_first=False) -> str:
    s = summarize(clusters, stats)
    lines = [
        "Keyword Cluster & Topical Map Builder",
        "=" * 44,
        f"Keywords: {s['keywords']}  Clusters: {s['clusters']}  Hubs: {s['hubs']}  "
        f"Total volume: {_fmt(s['total_volume'])}",
        f"Singletons: {s['singletons']}  Quick wins: {s['quick_wins']}  "
        f"Cannibalization flags: {s['cannibalization_flags']}",
        "",
        "Top clusters by priority:",
    ]
    for c in clusters[:15]:
        lines.append(
            f"  [{c.grade} {c.priority:5.1f}] {c.name} — {c.size} kw, "
            f"vol {_fmt(c.total_volume)}, {c.dominant_intent}, {c.page_type}, /{c.slug}/")
        for flag in c.cannibalization:
            lines.append(f"      ⚠ cannibalization: {flag['message']} {flag['urls']}")
    lines += ["", "Topical hubs (pillar first):"]
    for hub in build_hubs(clusters):
        spokes = ", ".join(sp.name for sp in hub["spokes"]) or "—"
        lines.append(f"  {hub['hub']}: pillar '{hub['pillar'].name}' | spokes: {spokes}")
    lines += ["", "Publishing calendar:"]
    for week in content_calendar(clusters, per_week, quick_wins_first):
        items = "; ".join(i["cluster"] + (" ★" if i["quick_win"] else "")
                          for i in week["items"])
        lines.append(f"  Week {week['week']}: {items}")
    return "\n".join(lines) + "\n"


def markdown_report(clusters, stats=None, per_week=2, quick_wins_first=False) -> str:
    s = summarize(clusters, stats)
    out = [
        "# Keyword Clusters & Topical Map", "",
        f"- Keywords: **{s['keywords']}** · Clusters: **{s['clusters']}** · "
        f"Hubs: **{s['hubs']}** · Total volume: **{_fmt(s['total_volume'])}**",
        f"- Singletons: {s['singletons']} · Quick wins: {s['quick_wins']} · "
        f"Cannibalization flags: {s['cannibalization_flags']}", "",
        "## Clusters by priority", "",
        "| # | Cluster | Kw | Volume | Intent | Page type | Priority | Slug |",
        "|---|---------|----|--------|--------|-----------|----------|------|",
    ]
    for c in clusters:
        out.append(f"| {c.id} | {c.name} | {c.size} | {_fmt(c.total_volume)} | "
                   f"{c.dominant_intent} | {c.page_type} | {c.grade} {c.priority} | /{c.slug}/ |")
    for c in clusters:
        out += ["", f"### {c.name}", "",
                f"- Title idea: {c.title_idea}",
                f"- Avg difficulty: {_fmt(c.avg_difficulty)} · Avg CPC: {_fmt(c.avg_cpc)}",
                "- Keywords: " + ", ".join(k.text for k in c.keywords)]
        for flag in c.cannibalization:
            out.append(f"- ⚠ **Cannibalization:** {flag['message']} URLs: {', '.join(flag['urls'])}")
        for note in c.near_duplicates:
            out.append(f"- ⚠ Near-duplicate: {note}")
    out += ["", "## Topical map", ""]
    for hub in build_hubs(clusters):
        out.append(f"- **{hub['hub']}** — pillar: {hub['pillar'].name}")
        for spoke in hub["spokes"]:
            out.append(f"  - spoke: {spoke.name}")
    out += ["", "## Internal linking suggestions", ""]
    for link in linking_suggestions(build_hubs(clusters)):
        out.append(f"- ({link['type']}) {link['from']} → {link['to']} "
                   f"(anchor: \"{link['anchor']}\")")
    out += ["", "## Publishing calendar", ""]
    for week in content_calendar(clusters, per_week, quick_wins_first):
        out.append(f"**Week {week['week']}**")
        for item in week["items"]:
            star = " ★ quick win" if item["quick_win"] else ""
            out.append(f"- {item['cluster']} ({item['page_type']}, "
                       f"priority {item['priority']}){star}")
        out.append("")
    return "\n".join(out)


def json_report(clusters, stats=None, per_week=2, quick_wins_first=False) -> str:
    hubs = build_hubs(clusters)
    payload = {
        "summary": summarize(clusters, stats),
        "clusters": [c.to_dict() for c in clusters],
        "hubs": [{"hub": h["hub"], "pillar": h["pillar"].name,
                  "spokes": [sp.name for sp in h["spokes"]],
                  "total_volume": h["total_volume"]} for h in hubs],
        "links": linking_suggestions(hubs),
        "calendar": content_calendar(clusters, per_week, quick_wins_first),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def csv_report(clusters, stats=None, **_kw) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["keyword", "cluster", "cluster_id", "intent", "intent_modifier",
                     "volume", "difficulty", "cpc", "current_url", "position",
                     "page_type", "slug", "priority", "grade"])
    for c in clusters:
        for k in c.keywords:
            writer.writerow([k.text, c.name, c.id, k.intent, k.intent_modifier,
                             k.volume, k.difficulty, k.cpc, k.url, k.position,
                             c.page_type, c.slug, c.priority, c.grade])
    return buf.getvalue()


def html_report(clusters, stats=None, per_week=2, quick_wins_first=False) -> str:
    s = summarize(clusters, stats)
    e = html.escape
    rows = "".join(
        f"<tr><td>{c.id}</td><td>{e(c.name)}</td><td>{c.size}</td>"
        f"<td>{_fmt(c.total_volume)}</td><td>{e(c.dominant_intent)}</td>"
        f"<td>{e(c.page_type)}</td><td>{c.grade} {c.priority}</td>"
        f"<td>/{e(c.slug)}/</td></tr>" for c in clusters)
    sections = []
    for c in clusters:
        kws = "".join(f"<li>{e(k.text)} ({e(k.intent)}, vol {_fmt(k.volume)})</li>"
                      for k in c.keywords)
        flags = "".join(f"<p class='warn'>⚠ {e(f['message'])} "
                        f"{e(', '.join(f['urls']))}</p>" for f in c.cannibalization)
        sections.append(f"<section><h3>{e(c.name)}</h3><p>{e(c.title_idea)}</p>"
                        f"{flags}<ul>{kws}</ul></section>")
    hubs = "".join(
        f"<li><strong>{e(h['hub'])}</strong> — pillar: {e(h['pillar'].name)}"
        + "".join(f"<br>spoke: {e(sp.name)}" for sp in h["spokes"]) + "</li>"
        for h in build_hubs(clusters))
    weeks = "".join(
        f"<li>Week {w['week']}: " + "; ".join(e(i["cluster"]) for i in w["items"]) + "</li>"
        for w in content_calendar(clusters, per_week, quick_wins_first))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Keyword Clusters &amp; Topical Map</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem;color:#14213d}}
table{{border-collapse:collapse}}th,td{{border:1px solid #ccc;padding:.4rem .6rem}}
th{{background:#0a1931;color:#fff}}.warn{{color:#b00020}}</style></head>
<body><h1>Keyword Clusters &amp; Topical Map</h1>
<p>{s['keywords']} keywords · {s['clusters']} clusters · {s['hubs']} hubs ·
total volume {_fmt(s['total_volume'])} · cannibalization flags
{s['cannibalization_flags']}</p>
<table><tr><th>#</th><th>Cluster</th><th>Kw</th><th>Volume</th><th>Intent</th>
<th>Page type</th><th>Priority</th><th>Slug</th></tr>{rows}</table>
<h2>Clusters</h2>{''.join(sections)}
<h2>Topical map</h2><ul>{hubs}</ul>
<h2>Publishing calendar</h2><ul>{weeks}</ul>
</body></html>
"""


RENDERERS = {"terminal": terminal_report, "md": markdown_report,
             "markdown": markdown_report, "json": json_report,
             "csv": csv_report, "html": html_report}
