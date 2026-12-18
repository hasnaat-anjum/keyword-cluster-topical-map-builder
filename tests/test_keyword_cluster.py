"""Test suite: import, intent, text, clustering, analysis, topical map,
reports, store and CLI. Run: python -m unittest discover -s tests -v"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from keyword_cluster.analysis import analyse_all, grade_for, priority_score  # noqa: E402
from keyword_cluster.cli import main  # noqa: E402
from keyword_cluster.clustering import cluster_keywords, similarity  # noqa: E402
from keyword_cluster.importer import (import_csv_text, import_file,  # noqa: E402
                                      import_txt_text, parse_number)
from keyword_cluster.intent import classify_intent  # noqa: E402
from keyword_cluster.models import Cluster, Keyword  # noqa: E402
from keyword_cluster.reports import (csv_report, html_report, json_report,  # noqa: E402
                                     markdown_report, summarize, terminal_report)
from keyword_cluster.store import Store, compare_projects  # noqa: E402
from keyword_cluster.text import slugify, stem, token_set, tokenize  # noqa: E402
from keyword_cluster.topical import (build_hubs, content_calendar,  # noqa: E402
                                     is_quick_win, linking_suggestions)


def kw(text, volume=1000, **kw_):
    k = Keyword(text=text, volume=volume, **kw_)
    k.intent, k.intent_modifier = classify_intent(text)
    return k


def clustered(texts, **opts):
    return analyse_all(cluster_keywords([kw(t, v) for t, v in texts], **opts))


class TestParseNumber(unittest.TestCase):
    def test_plain(self): self.assertEqual(parse_number("12100"), 12100)
    def test_commas(self): self.assertEqual(parse_number("12,100"), 12100)
    def test_dollar(self): self.assertEqual(parse_number("$1.85"), 1.85)
    def test_percent(self): self.assertEqual(parse_number("45%"), 45)
    def test_k_suffix(self): self.assertEqual(parse_number("1.2k"), 1200)
    def test_m_suffix(self): self.assertEqual(parse_number("2m"), 2_000_000)
    def test_empty(self): self.assertIsNone(parse_number(""))
    def test_na(self): self.assertIsNone(parse_number("n/a"))
    def test_dash(self): self.assertIsNone(parse_number("-"))
    def test_none(self): self.assertIsNone(parse_number(None))
    def test_numeric_passthrough(self): self.assertEqual(parse_number(7), 7.0)
    def test_garbage(self): self.assertIsNone(parse_number("abc"))


class TestImportCsv(unittest.TestCase):
    def test_basic(self):
        kws, _ = import_csv_text("keyword,volume\nespresso machine,100\n")
        self.assertEqual(kws[0].volume, 100)

    def test_alias_query(self):
        kws, _ = import_csv_text("Query,Search Volume\ncoffee grinder,200\n")
        self.assertEqual((kws[0].text, kws[0].volume), ("coffee grinder", 200))

    def test_alias_term_kd(self):
        kws, _ = import_csv_text("term,kd\nlatte art,33\n")
        self.assertEqual(kws[0].difficulty, 33)

    def test_alias_url_position(self):
        kws, _ = import_csv_text("keyword,ranking url,rank\na b,https://x.test,5\n")
        self.assertEqual((kws[0].url, kws[0].position), ("https://x.test", 5))

    def test_tolerant_numbers(self):
        kws, _ = import_csv_text('keyword,volume,cpc\n"a b","12,100",$1.85\n')
        self.assertEqual((kws[0].volume, kws[0].cpc), (12100, 1.85))

    def test_dedupe_normalized(self):
        kws, stats = import_csv_text("keyword,volume\nEspresso Machine,10\nespresso  machine,99\n")
        self.assertEqual(len(kws), 1)
        self.assertEqual(stats["duplicates"], 1)
        self.assertEqual(kws[0].volume, 99)  # richest row wins

    def test_blank_rows_skipped(self):
        kws, stats = import_csv_text("keyword,volume\n,10\na b,5\n")
        self.assertEqual((len(kws), stats["skipped"]), (1, 1))

    def test_semicolon_delimiter(self):
        kws, _ = import_csv_text("keyword;volume\ncoffee beans;300\n")
        self.assertEqual(kws[0].volume, 300)

    def test_no_header_first_column(self):
        kws, _ = import_csv_text("espresso machine\ncoffee grinder\n")
        self.assertGreaterEqual(len(kws), 1)

    def test_intent_assigned(self):
        kws, _ = import_csv_text("keyword\nbest coffee grinder\n")
        self.assertEqual(kws[0].intent, "commercial")

    def test_missing_metrics_default(self):
        kws, _ = import_csv_text("keyword\ncoffee grinder\n")
        self.assertEqual((kws[0].volume, kws[0].difficulty), (0.0, None))


class TestImportTxt(unittest.TestCase):
    def test_lines(self):
        kws, _ = import_txt_text("espresso machine\ncoffee grinder\n")
        self.assertEqual(len(kws), 2)

    def test_blank_lines(self):
        kws, stats = import_txt_text("\n\na b\n\n")
        self.assertEqual((len(kws), stats["skipped"]), (1, 3))

    def test_dedupe(self):
        kws, stats = import_txt_text("a b\nA B\n")
        self.assertEqual((len(kws), stats["duplicates"]), (1, 1))

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            import_file("/nonexistent/keywords.csv")


class TestIntent(unittest.TestCase):
    def check(self, text, intent):
        self.assertEqual(classify_intent(text)[0], intent, text)

    def test_how_informational(self): self.check("how to clean a grinder", "informational")
    def test_what_informational(self): self.check("what is espresso", "informational")
    def test_guide_informational(self): self.check("espresso extraction guide", "informational")
    def test_best_commercial(self): self.check("best espresso machine", "commercial")
    def test_vs_commercial(self): self.check("aeropress vs french press", "commercial")
    def test_review_commercial(self): self.check("coffee grinder reviews", "commercial")
    def test_buy_transactional(self): self.check("buy coffee beans", "transactional")
    def test_price_transactional(self): self.check("espresso machine price", "transactional")
    def test_cheap_transactional(self): self.check("cheap espresso machine", "transactional")
    def test_near_me_local(self): self.check("coffee shop near me", "local")
    def test_local_beats_buy(self): self.check("buy coffee near me", "local")
    def test_login_navigational(self): self.check("starbucks login", "navigational")
    def test_official_site_navigational(self): self.check("nespresso official site", "navigational")
    def test_bare_phrase_commercial(self): self.check("espresso machine", "commercial")
    def test_single_word_informational(self): self.check("espresso", "informational")
    def test_modifier_reported(self):
        self.assertEqual(classify_intent("best grinder"), ("commercial", "best"))
    def test_modifier_empty_default(self):
        self.assertEqual(classify_intent("espresso machine")[1], "")


class TestText(unittest.TestCase):
    def test_tokenize_lower(self): self.assertEqual(tokenize("Espresso Machine"), ["espresso", "machine"])
    def test_stopwords_removed(self): self.assertNotIn("the", tokenize("the best grinder"))
    def test_intent_words_removed(self): self.assertEqual(tokenize("best coffee grinder"), ["coffee", "grinder"])
    def test_stem_plural(self): self.assertEqual(stem("beans"), "bean")
    def test_stem_machines(self): self.assertEqual(stem("machines"), "machine")
    def test_stem_ing(self): self.assertEqual(stem("cleaning"), "clean")
    def test_stem_ed(self): self.assertEqual(stem("roasted"), "roast")
    def test_stem_ies(self): self.assertEqual(stem("accessories"), "accessory")
    def test_stem_short_untouched(self): self.assertEqual(stem("art"), "art")
    def test_stem_ss_untouched(self): self.assertEqual(stem("glass"), "glass")
    def test_synonym_maker(self): self.assertIn("machine", token_set("espresso maker"))
    def test_synonym_affordable(self): self.assertIn("cheap", token_set("affordable grinder"))
    def test_synonym_versus(self):
        self.assertIn("vs", tokenize("aeropress versus french", content_only=False))
    def test_slugify(self): self.assertEqual(slugify("Best Espresso Machine!"), "best-espresso-machine")
    def test_slugify_empty(self): self.assertEqual(slugify("!!!"), "untitled")


class TestClustering(unittest.TestCase):
    SAMPLE = [("espresso machine", 5000), ("best espresso machine", 3000),
              ("coffee grinder", 4000), ("best coffee grinder", 2000)]

    def test_groups_similar(self):
        self.assertEqual(len(cluster_keywords([kw(t, v) for t, v in self.SAMPLE])), 2)

    def test_intent_guard(self):
        clusters = cluster_keywords([kw("best espresso machine", 3000),
                                     kw("how to clean an espresso machine", 2000)])
        self.assertEqual(len(clusters), 2)

    def test_allow_mixed_intent(self):
        clusters = cluster_keywords(
            [kw("espresso machine", 3000), kw("how to use espresso machine", 2000)],
            threshold=0.3, allow_mixed_intent=True)
        self.assertEqual(len(clusters), 1)

    def test_threshold_high_splits(self):
        clusters = cluster_keywords([kw("espresso machine", 5000),
                                     kw("best espresso machine under 500", 3000)],
                                    threshold=0.99)
        self.assertEqual(len(clusters), 2)

    def test_deterministic(self):
        a = [sorted(k.text for k in c.keywords) for c in
             cluster_keywords([kw(t, v) for t, v in self.SAMPLE])]
        b = [sorted(k.text for k in c.keywords) for c in
             cluster_keywords([kw(t, v) for t, v in reversed(self.SAMPLE)])]
        self.assertEqual(sorted(a), sorted(b))

    def test_seed_is_highest_volume(self):
        clusters = clustered(self.SAMPLE)
        names = {c.name for c in clusters}
        self.assertIn("espresso machine", names)

    def test_similarity_identical(self):
        self.assertEqual(similarity({"a", "b"}, {"a", "b"}), 1.0)

    def test_similarity_disjoint(self):
        self.assertEqual(similarity({"a"}, {"b"}), 0.0)

    def test_similarity_empty(self):
        self.assertEqual(similarity(set(), {"b"}), 0.0)

    def test_similarity_bounds(self):
        score = similarity({"a", "b", "c"}, {"a", "b"})
        self.assertTrue(0 < score < 1)

    def test_singleton_kept(self):
        clusters = cluster_keywords([kw("unique phrase here", 10)])
        self.assertEqual(len(clusters), 1)
        self.assertTrue(clusters[0].is_singleton)


class TestAnalysis(unittest.TestCase):
    def test_totals(self):
        c = clustered([("espresso machine", 100), ("best espresso machine", 50)])[0]
        self.assertEqual(c.total_volume, 150)

    def test_avg_difficulty(self):
        kws = [kw("espresso machine", 100, difficulty=40),
               kw("best espresso machine", 50, difficulty=60)]
        self.assertEqual(analyse_all(cluster_keywords(kws))[0].avg_difficulty, 50)

    def test_slug(self):
        c = clustered([("best espresso machine", 100)])[0]
        self.assertEqual(c.slug, "best-espresso-machine")

    def test_title_idea_nonempty(self):
        self.assertTrue(clustered([("espresso machine", 100)])[0].title_idea)

    def test_page_type_local(self):
        c = clustered([("coffee shop near me", 100)])[0]
        self.assertEqual(c.page_type, "Local landing page")

    def test_page_type_product(self):
        c = clustered([("buy espresso machine", 100)])[0]
        self.assertEqual(c.page_type, "Product page")

    def test_page_type_comparison(self):
        c = clustered([("aeropress vs french press", 100)])[0]
        self.assertEqual(c.page_type, "Comparison page")

    def test_page_type_guide(self):
        c = clustered([("how to make espresso", 100)])[0]
        self.assertEqual(c.page_type, "Pillar guide")

    def test_priority_bounds(self):
        c = Cluster(id=1, name="x", keywords=[kw("x y", 10 ** 9, difficulty=0, cpc=99)])
        c.total_volume, c.avg_difficulty, c.avg_cpc = 10 ** 9, 0, 99
        c.dominant_intent = "transactional"
        self.assertLessEqual(priority_score(c), 100)

    def test_priority_minimum(self):
        c = Cluster(id=1, name="x", keywords=[kw("x y", 0)])
        c.total_volume = 0
        self.assertGreaterEqual(priority_score(c), 0)

    def test_grade_a(self): self.assertEqual(grade_for(80), "A")
    def test_grade_f(self): self.assertEqual(grade_for(10), "F")
    def test_grade_boundaries(self):
        self.assertEqual((grade_for(75), grade_for(60), grade_for(45), grade_for(30)),
                         ("A", "B", "C", "D"))

    def test_cannibalization_flag(self):
        kws = [kw("espresso machine", 100, url="https://x.test/a"),
               kw("best espresso machine", 90, url="https://x.test/b")]
        c = analyse_all(cluster_keywords(kws))[0]
        self.assertEqual(len(c.cannibalization), 1)
        self.assertEqual(len(c.cannibalization[0]["urls"]), 2)

    def test_no_cannibalization_single_url(self):
        kws = [kw("espresso machine", 100, url="https://x.test/a"),
               kw("best espresso machine", 90, url="https://x.test/a")]
        self.assertEqual(analyse_all(cluster_keywords(kws))[0].cannibalization, [])

    def test_near_duplicate_across_intents(self):
        clusters = clustered([("espresso vs coffee", 100),
                              ("difference between espresso and coffee", 90)])
        self.assertTrue(any(c.near_duplicates for c in clusters))

    def test_intent_mix(self):
        c = clustered([("espresso machine", 100), ("best espresso machine", 50)])[0]
        self.assertEqual(c.intent_mix, {"commercial": 2})


class TestTopical(unittest.TestCase):
    def setUp(self):
        self.clusters = clustered([
            ("espresso machine", 5000), ("best espresso machine", 3000),
            ("how to clean an espresso machine", 1000), ("coffee grinder", 4000),
            ("best coffee grinder", 2000)])

    def test_hubs_grouped_by_head(self):
        hubs = build_hubs(self.clusters)
        self.assertIn("espresso", {h["hub"] for h in hubs})

    def test_pillar_is_top_priority(self):
        for hub in build_hubs(self.clusters):
            if hub["spokes"]:
                self.assertGreaterEqual(hub["pillar"].priority,
                                        hub["spokes"][0].priority)

    def test_linking_spoke_to_pillar(self):
        types = {l["type"] for l in linking_suggestions(build_hubs(self.clusters))}
        self.assertIn("spoke->pillar", types)
        self.assertIn("pillar->spoke", types)

    def test_calendar_weeks(self):
        weeks = content_calendar(self.clusters, per_week=1)
        self.assertEqual(len(weeks), len(self.clusters))
        self.assertEqual(weeks[0]["week"], 1)

    def test_calendar_per_week(self):
        weeks = content_calendar(self.clusters, per_week=2)
        self.assertTrue(all(len(w["items"]) <= 2 for w in weeks))

    def test_quick_win_detection(self):
        c = Cluster(id=1, name="x", keywords=[kw("x y", 1000)])
        c.avg_difficulty, c.total_volume = 20, 1000
        self.assertTrue(is_quick_win(c))
        c.avg_difficulty = 80
        self.assertFalse(is_quick_win(c))

    def test_quick_wins_first(self):
        easy = kw("easy topic guide", 600, difficulty=10)
        hard = kw("hard topic guide", 9000, difficulty=90)
        clusters = analyse_all(cluster_keywords([easy, hard]))
        weeks = content_calendar(clusters, per_week=1, quick_wins_first=True)
        self.assertEqual(weeks[0]["items"][0]["cluster"], "easy topic guide")


class TestReports(unittest.TestCase):
    def setUp(self):
        self.clusters = clustered([("espresso machine", 5000),
                                   ("best <script> grinder", 100)])

    def test_terminal(self):
        self.assertIn("Clusters:", terminal_report(self.clusters))

    def test_markdown_table(self):
        self.assertIn("| Cluster |", markdown_report(self.clusters))

    def test_json_valid(self):
        data = json.loads(json_report(self.clusters))
        self.assertEqual(data["summary"]["keywords"], 2)

    def test_csv_header_and_rows(self):
        lines = csv_report(self.clusters).strip().splitlines()
        self.assertTrue(lines[0].startswith("keyword,cluster"))
        self.assertEqual(len(lines), 3)

    def test_html_escapes(self):
        out = html_report(self.clusters)
        self.assertNotIn("<script> grinder", out)
        self.assertIn("&lt;script&gt;", out)

    def test_html_self_contained(self):
        self.assertIn("<style>", html_report(self.clusters))

    def test_summary_counts(self):
        s = summarize(self.clusters)
        self.assertEqual((s["keywords"], s["total_volume"]), (2, 5100))


class TestStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(self.tmp.name)
        self.clusters = clustered([("espresso machine", 5000),
                                   ("coffee grinder", 3000)])

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_and_list(self):
        self.store.save_project("demo", self.clusters)
        self.assertEqual([p["name"] for p in self.store.list_projects()], ["demo"])

    def test_show_missing(self):
        self.assertIsNone(self.store.get_project("nope"))

    def test_delete(self):
        self.store.save_project("demo", self.clusters)
        self.assertTrue(self.store.delete_project("demo"))
        self.assertFalse(self.store.delete_project("demo"))

    def test_backup_created(self):
        self.store.save_project("a", self.clusters)
        self.store.save_project("b", self.clusters)
        self.assertTrue((Path(self.tmp.name) / "projects.json.bak").exists())

    def test_history_grows(self):
        self.store.save_project("a", self.clusters)
        record = self.store.save_project("a", self.clusters)
        self.assertEqual(len(record["history"]), 2)

    def test_clusters_roundtrip(self):
        self.store.save_project("a", self.clusters)
        loaded = self.store.clusters_of("a")
        self.assertEqual(sum(c.size for c in loaded), 2)

    def test_compare(self):
        self.store.save_project("a", self.clusters)
        bigger = clustered([("espresso machine", 5000), ("coffee grinder", 3000),
                            ("latte art guide", 100)])
        self.store.save_project("b", bigger)
        diff = compare_projects(self.store, "a", "b")
        self.assertEqual(diff["new_keywords"], ["latte art guide"])
        self.assertEqual(diff["removed_keywords"], [])

    def test_compare_missing_raises(self):
        with self.assertRaises(KeyError):
            compare_projects(self.store, "a", "b")


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_demo(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("Keywords: 61", out)

    def test_demo_json(self):
        code, out, _ = self.run_cli(["demo", "--format", "json"])
        self.assertEqual(json.loads(out)["summary"]["keywords"], 61)

    def test_cluster_missing_file(self):
        code, _, err = self.run_cli(["cluster", "/nonexistent/x.csv"])
        self.assertEqual(code, 1)
        self.assertIn("not found", err)

    def test_cluster_txt_and_save_export_compare(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "kw.txt"
            src.write_text("espresso machine\nbest espresso machine\ncoffee grinder\n")
            code, out, _ = self.run_cli(
                ["cluster", str(src), "--save", "p1", "--data-dir", tmp])
            self.assertEqual(code, 0)
            self.assertIn("Saved project 'p1'", out)
            code, out, _ = self.run_cli(["projects", "--data-dir", tmp, "list"])
            self.assertIn("p1", out)
            code, out, _ = self.run_cli(
                ["export", "p1", "--format", "md", "--data-dir", tmp])
            self.assertIn("# Keyword Clusters", out)
            code, out, _ = self.run_cli(
                ["compare", "p1", "p1", "--data-dir", tmp])
            self.assertEqual(json.loads(out)["cluster_change"], 0)
            code, out, _ = self.run_cli(
                ["projects", "--data-dir", tmp, "delete", "p1"])
            self.assertEqual(code, 0)

    def test_export_missing_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, _, err = self.run_cli(["export", "nope", "--data-dir", tmp])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
