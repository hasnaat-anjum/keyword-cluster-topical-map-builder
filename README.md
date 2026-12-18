# Keyword Cluster & Topical Map Builder

Turn a raw keyword list into a complete page plan: intent-aware clusters, a
pillar/spoke topical map, internal-linking suggestions, a publishing
calendar, and cannibalization warnings — **free, local, unlimited, no API
key**. Python standard library only.

## The problem (demand & gap)

SEOs and freelancers have to turn keyword exports into page plans constantly.
The good SERP-based clustering tools are paid (Keyword Insights ~$58/mo,
or locked inside Semrush/Ahrefs suites), while free tools cap you at
100–500 keywords per run or group by wording only — happily merging
informational and commercial intent into one page that ranks for neither.
This tool is free, runs locally on your own machine, has no keyword cap,
is **intent-aware** (different search intent = different page, by default),
and needs no account or API key.

## Who benefits

- **Freelance SEOs** building content plans for clients from Keyword
  Planner / Semrush / Ahrefs exports.
- **Bloggers & niche-site owners** deciding what page to write next.
- **Small businesses & agencies** auditing an existing site for
  cannibalization (multiple URLs fighting for the same cluster).

## Features

- **Tolerant import** — CSV with header aliases (`keyword/query/term`,
  `volume/search volume`, `difficulty/kd`, `cpc`, `current url/url/ranking
  url`, `position/rank`), semicolon/tab delimiters, numbers like `12,100`,
  `$1.85`, `45%`, `1.2k`; or plain TXT, one keyword per line. Duplicates are
  merged (richest row wins), broken rows are counted, not fatal.
- **Explainable intent classification** — informational / commercial /
  transactional / navigational / local, rule-based, and every keyword
  reports the exact modifier that matched (`best`, `near me`, `how`, …).
- **Semantic clustering** — tokenisation, stopword removal, stemming-lite,
  a small synonym map (`maker → machine`, `affordable → cheap`), and
  IDF-weighted token overlap (rare topical words outweigh words in half the
  list) with a head-term bonus. Greedy leader clustering seeded by volume;
  fully deterministic. `--threshold` tunes tightness, `--allow-mixed-intent`
  disables the intent guard.
- **Cluster analysis** — name from the head keyword, total volume, average
  difficulty/CPC, intent mix, page-type recommendation (pillar guide,
  product, category/buying guide, comparison, local landing, FAQ),
  suggested URL slug, title idea, and a 0–100 priority score with grade
  (log volume + difficulty + CPC/intent value + cluster size).
- **Cannibalization & near-duplicate flags** — clusters where 2+ of your
  URLs already rank, and near-identical keywords split across clusters.
- **Topical map** — clusters grouped into hubs by head topic; pillar =
  highest-priority cluster, spokes = the rest, with spoke→pillar,
  pillar→spoke and sibling internal-linking suggestions (with anchor text).
- **Publishing calendar** — ordered by priority into weeks (`--per-week`),
  with `--quick-wins-first` to surface low-difficulty, decent-volume wins.
- **Reports** — terminal summary, Markdown, JSON, CSV (one row per keyword),
  and a self-contained HTML report (inline CSS, no JavaScript).
- **Saved projects** — atomic JSON store with `.bak` backup
  (`~/.keyword-cluster/` or `--data-dir`), run history, list/show/delete,
  and `compare` to diff two runs (new/removed keywords, cluster and volume
  change).

## Quick start

No installation, no dependencies (Python 3.10+):

```bash
python3 main.py demo                       # bundled coffee-shop demo
python3 main.py cluster keywords.csv       # your own export
python3 main.py cluster keywords.csv --format md --out plan.md --save client-a
python3 main.py projects list
python3 main.py export client-a --format html --out plan.html
python3 main.py compare client-a client-b
```

## Demo (real output)

The bundled `examples/keywords.csv` (61 coffee/espresso keywords with
volume, difficulty, CPC and some ranking URLs) produces:

```
Keywords: 61  Clusters: 29  Hubs: 12  Total volume: 759,800
Singletons: 13  Quick wins: 9  Cannibalization flags: 1

Top clusters by priority:
  [A  77.2] espresso machine — 9 kw, vol 165,000, commercial, Comparison page, /espresso-machine/
      ⚠ cannibalization: 3 URLs rank for this cluster — consolidate to one page.
  [A  75.5] cheap espresso machine — 5 kw, vol 26,200, transactional, Product page
  [B  68.9] coffee grinder — 4 kw, vol 78,900, commercial, Comparison page
```

Note how `espresso machine` (commercial), `cheap espresso machine`
(transactional) and `how to clean an espresso machine` (informational)
stay in separate clusters — three different pages — while the tool flags
that three existing URLs already compete for the first one. Sample outputs
are in `examples/report.md` and `examples/clusters.csv`.

## Usage examples

```bash
# Tighter clusters, quick wins first, 3 pages a week
python3 main.py cluster keywords.csv --threshold 0.55 --quick-wins-first --per-week 3

# Plain keyword list, CSV out for a spreadsheet
python3 main.py cluster keywords.txt --format csv --out clusters.csv

# Save each client, diff this month against last month
python3 main.py cluster may.csv --save client-may
python3 main.py cluster june.csv --save client-june
python3 main.py compare client-may client-june
```

Run `python3 main.py --help` (or `--help` on any subcommand) for all options.

## How clustering works — and its honest limits

Keywords are normalised (lowercase, stopwords/intent words removed, light
stemming, synonyms), then compared with IDF-weighted Jaccard + containment
similarity plus a head-term bonus. The highest-volume keyword seeds a
cluster; later keywords join the best-matching seed above the threshold —
but never across an intent boundary unless you opt in.

This is **semantic** clustering, not SERP clustering: it cannot see that
Google returns the same pages for two differently-worded queries. In
exchange it is instant, free, unlimited, private (your keyword lists never
leave your machine), and every decision is explainable. Treat the output as
a strong first-draft page plan to review, especially singletons and
near-duplicate flags, and lower `--threshold` if clusters look fragmented
or raise it if they look bloated.

## Project structure

```
keyword_cluster/
  importer.py    CSV/TXT import, header aliases, tolerant numbers
  intent.py      rule-based intent classification
  text.py        tokenisation, stemming-lite, synonyms, slugs
  clustering.py  IDF-weighted similarity + leader clustering
  analysis.py    page type, slug, title, priority, cannibalization
  topical.py     hubs, pillar/spoke, linking, calendar
  reports.py     terminal / Markdown / JSON / CSV / HTML renderers
  store.py       atomic JSON project store + compare
  cli.py         subcommands: cluster, demo, projects, compare, export
examples/        demo keywords + generated report.md / clusters.csv
tests/           114-test unittest suite
main.py          entry point
```

## Tests

```bash
python3 -m unittest discover -s tests -v
# Ran 114 tests — OK
```

Coverage includes import aliases and tolerant numbers, dedupe, every intent
class, stemming/synonyms, the intent guard, threshold behaviour,
determinism, priority-score bounds, cannibalization, hubs/linking,
calendar ordering, HTML escaping, atomic store + `.bak`, compare, and CLI
smoke tests.

## Technologies

Python 3.10+ standard library only — no third-party packages, no API keys.

## License

MIT — see [LICENSE](LICENSE).

---

Built by **Hasnaat Anjum** ([@hasnaat-anjum](https://github.com/hasnaat-anjum))
as part of a daily open-source project series for freelancers, sellers,
marketers and small businesses.
