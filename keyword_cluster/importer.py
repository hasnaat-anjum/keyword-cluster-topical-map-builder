"""Import keywords from CSV exports (Semrush/Ahrefs/Keyword Planner style)
or a plain text file with one keyword per line.

Tolerant by design: header aliases, numbers with commas/%/$, duplicate
rows and broken rows are handled with counts instead of crashes.
"""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from .intent import classify_intent
from .models import Keyword

HEADER_ALIASES = {
    "keyword": {"keyword", "query", "term", "keywords", "search term"},
    "volume": {"volume", "search volume", "monthly searches", "searches",
               "avg monthly searches", "sv"},
    "difficulty": {"difficulty", "kd", "keyword difficulty", "seo difficulty"},
    "cpc": {"cpc", "cost per click", "avg cpc"},
    "url": {"current url", "url", "ranking url", "page", "landing page"},
    "position": {"position", "rank", "ranking position", "pos"},
}


def parse_number(raw) -> float | None:
    """Parse '12,100', '$1.85', '45%', '1.2k' etc. None when unparseable."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip().lower().replace(",", "").replace("$", "")
    text = text.replace("%", "").strip()
    if not text or text in {"-", "n/a", "na", "none"}:
        return None
    multiplier = 1.0
    if text.endswith("k"):
        multiplier, text = 1_000.0, text[:-1]
    elif text.endswith("m"):
        multiplier, text = 1_000_000.0, text[:-1]
    try:
        return float(text) * multiplier
    except ValueError:
        match = re.search(r"-?\d+(?:\.\d+)?", text)
        return float(match.group()) * multiplier if match else None


def _map_headers(fieldnames) -> dict[str, str]:
    mapping = {}
    for name in fieldnames or []:
        key = " ".join(str(name).strip().lower().split())
        for field, aliases in HEADER_ALIASES.items():
            if key in aliases and field not in mapping:
                mapping[field] = name
    return mapping


def import_csv_text(text: str) -> tuple[list[Keyword], dict]:
    """Parse CSV text. Returns (keywords, stats)."""
    stats = {"rows": 0, "skipped": 0, "duplicates": 0, "errors": 0}
    # Sniff delimiter (exports are often semicolon/tab separated in the EU).
    sample = text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    mapping = _map_headers(reader.fieldnames)
    if "keyword" not in mapping:
        # No recognisable header: treat first column as keyword, rest ignored.
        if not reader.fieldnames:
            return [], stats
        mapping = {"keyword": reader.fieldnames[0]}
    keywords, seen = [], {}
    for row in reader:
        stats["rows"] += 1
        try:
            raw_kw = (row.get(mapping["keyword"]) or "").strip()
            if not raw_kw:
                stats["skipped"] += 1
                continue
            kw = Keyword(
                text=" ".join(raw_kw.split()),
                volume=parse_number(row.get(mapping.get("volume", ""))) or 0.0,
                difficulty=parse_number(row.get(mapping.get("difficulty", ""))),
                cpc=parse_number(row.get(mapping.get("cpc", ""))),
                url=(row.get(mapping.get("url", "")) or "").strip(),
                position=parse_number(row.get(mapping.get("position", ""))),
            )
        except Exception:  # one broken row must not kill the import
            stats["errors"] += 1
            continue
        _add(keywords, seen, kw, stats)
    return keywords, stats


def import_txt_text(text: str) -> tuple[list[Keyword], dict]:
    stats = {"rows": 0, "skipped": 0, "duplicates": 0, "errors": 0}
    keywords, seen = [], {}
    for line in text.splitlines():
        stats["rows"] += 1
        cleaned = " ".join(line.strip().strip(",").split())
        if not cleaned:
            stats["skipped"] += 1
            continue
        _add(keywords, seen, Keyword(text=cleaned), stats)
    return keywords, stats


def _add(keywords, seen, kw: Keyword, stats: dict) -> None:
    """Dedupe on the normalized form, keeping the richest row."""
    key = kw.normalized
    if key in seen:
        stats["duplicates"] += 1
        existing = seen[key]
        # Merge metrics from the duplicate instead of losing data.
        existing.volume = max(existing.volume, kw.volume)
        if existing.difficulty is None:
            existing.difficulty = kw.difficulty
        if existing.cpc is None:
            existing.cpc = kw.cpc
        if not existing.url:
            existing.url = kw.url
        if existing.position is None:
            existing.position = kw.position
        return
    kw.intent, kw.intent_modifier = classify_intent(kw.text)
    seen[key] = kw
    keywords.append(kw)


def import_file(path: str | Path) -> tuple[list[Keyword], dict]:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    if path.suffix.lower() in {".txt", ".list"}:
        return import_txt_text(text)
    # CSV by extension, or sniff: a comma/semicolon in the first lines.
    if path.suffix.lower() == ".csv" or "," in text.splitlines()[0:1][0] if text else False:
        return import_csv_text(text)
    return import_txt_text(text)
