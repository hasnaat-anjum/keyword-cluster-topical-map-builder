"""Command-line interface.

Subcommands: cluster, demo, projects (list/show/delete), compare, export.
Exit codes: 0 success, 1 user/data error, 2 argument error (argparse).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .analysis import analyse_all
from .clustering import DEFAULT_THRESHOLD, cluster_keywords
from .importer import import_file
from .reports import RENDERERS, summarize
from .store import Store, compare_projects

DEMO_CSV = Path(__file__).resolve().parent.parent / "examples" / "keywords.csv"


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD,
                        help=f"clustering similarity threshold (default {DEFAULT_THRESHOLD})")
    parser.add_argument("--allow-mixed-intent", action="store_true",
                        help="allow merging keywords of different search intent")
    parser.add_argument("--per-week", type=int, default=2,
                        help="pages per week in the publishing calendar (default 2)")
    parser.add_argument("--quick-wins-first", action="store_true",
                        help="schedule low-difficulty, decent-volume clusters first")
    parser.add_argument("--format", choices=sorted(RENDERERS), default="terminal",
                        help="report format (default terminal)")
    parser.add_argument("--out", help="write the report to this file instead of stdout")
    parser.add_argument("--save", metavar="NAME", help="save as a named project")
    parser.add_argument("--data-dir", help="project store directory "
                        "(default ~/.keyword-cluster)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="keyword-cluster",
        description="Cluster keywords by meaning + search intent, build a "
                    "topical map and a publishing calendar. Free, local, unlimited.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_cluster = sub.add_parser("cluster", help="cluster keywords from a CSV/TXT file")
    p_cluster.add_argument("file", help="CSV (keyword,volume,...) or TXT (one per line)")
    _add_common(p_cluster)

    p_demo = sub.add_parser("demo", help="run the bundled coffee-shop demo data")
    _add_common(p_demo)

    p_projects = sub.add_parser("projects", help="manage saved projects")
    p_projects.add_argument("--data-dir", help="project store directory")
    proj_sub = p_projects.add_subparsers(dest="action", required=True)
    proj_sub.add_parser("list", help="list saved projects")
    p_show = proj_sub.add_parser("show", help="show one saved project")
    p_show.add_argument("name")
    p_del = proj_sub.add_parser("delete", help="delete a saved project")
    p_del.add_argument("name")

    p_compare = sub.add_parser("compare", help="compare two saved projects")
    p_compare.add_argument("a")
    p_compare.add_argument("b")
    p_compare.add_argument("--data-dir", help="project store directory")

    p_export = sub.add_parser("export", help="export a saved project as a report")
    p_export.add_argument("name")
    p_export.add_argument("--format", choices=sorted(RENDERERS), default="md")
    p_export.add_argument("--out", help="output file (default stdout)")
    p_export.add_argument("--per-week", type=int, default=2)
    p_export.add_argument("--quick-wins-first", action="store_true")
    p_export.add_argument("--data-dir", help="project store directory")
    return parser


def _run_clustering(path: Path, args) -> int:
    try:
        keywords, stats = import_file(path)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not keywords:
        print("Error: no keywords found in the input file.", file=sys.stderr)
        return 1
    clusters = analyse_all(cluster_keywords(
        keywords, threshold=args.threshold,
        allow_mixed_intent=args.allow_mixed_intent))
    report = RENDERERS[args.format](
        clusters, stats, per_week=args.per_week,
        quick_wins_first=args.quick_wins_first)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"Report written to {args.out}")
    else:
        print(report, end="" if report.endswith("\n") else "\n")
    if args.save:
        Store(args.data_dir).save_project(args.save, clusters,
                                          source=str(path), stats=stats)
        print(f"Saved project '{args.save}' "
              f"({summarize(clusters)['clusters']} clusters).")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "cluster":
            return _run_clustering(Path(args.file), args)
        if args.command == "demo":
            if not DEMO_CSV.exists():
                print(f"Error: demo data not found at {DEMO_CSV}", file=sys.stderr)
                return 1
            return _run_clustering(DEMO_CSV, args)
        if args.command == "projects":
            store = Store(args.data_dir)
            if args.action == "list":
                projects = store.list_projects()
                if not projects:
                    print("No saved projects yet. Use: cluster <file> --save NAME")
                for p in projects:
                    s = p["summary"]
                    print(f"{p['name']}: {s['keywords']} keywords, {s['clusters']} "
                          f"clusters, volume {s['total_volume']:,.0f} "
                          f"(updated {p['updated_at']}, {len(p['history'])} run(s))")
                return 0
            if args.action == "show":
                record = store.get_project(args.name)
                if record is None:
                    print(f"Error: no saved project named '{args.name}'.",
                          file=sys.stderr)
                    return 1
                print(json.dumps({k: record[k] for k in
                                  ("name", "created_at", "updated_at", "source",
                                   "summary")}, indent=2))
                print(f"History: {len(record['history'])} run(s)")
                return 0
            if args.action == "delete":
                if store.delete_project(args.name):
                    print(f"Deleted project '{args.name}'.")
                    return 0
                print(f"Error: no saved project named '{args.name}'.", file=sys.stderr)
                return 1
        if args.command == "compare":
            result = compare_projects(Store(args.data_dir), args.a, args.b)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "export":
            clusters = Store(args.data_dir).clusters_of(args.name)
            report = RENDERERS[args.format](
                clusters, per_week=args.per_week,
                quick_wins_first=args.quick_wins_first)
            if args.out:
                Path(args.out).write_text(report, encoding="utf-8")
                print(f"Export written to {args.out}")
            else:
                print(report, end="" if report.endswith("\n") else "\n")
            return 0
    except KeyError as exc:
        print(f"Error: {exc.args[0]}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
