import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import blueprint  # noqa: E402
import core  # noqa: E402

CASES = json.loads((HERE / "fixtures" / "relevance.json").read_text(encoding="utf-8"))


class TestRelevance(unittest.TestCase):
    def test_expected_id_in_top3(self):
        for c in CASES:
            with self.subTest(query=c["query"]):
                res = core.search(c["query"], domain=c["domain"], n=3,
                                  data_dir=core.DATA_DIR, stack=c.get("stack"))
                ids = [h["id"] for h in res["hits"]]
                self.assertIn(c["expected_id"], ids, f"{c['query']!r} -> {ids}")

    def test_top1_cases(self):
        for c in CASES:
            if not c.get("top1"):
                continue
            with self.subTest(query=c["query"]):
                res = core.search(c["query"], domain=c["domain"], n=3,
                                  data_dir=core.DATA_DIR, stack=c.get("stack"))
                hits = res["hits"]
                self.assertEqual(hits[0]["id"], c["expected_id"],
                                 f"{c['query']!r} -> {[h['id'] for h in hits]}")
                if "min_margin" in c:
                    margin = hits[0]["_score"] - hits[1]["_score"]
                    self.assertGreaterEqual(margin, c["min_margin"], f"margin {margin:.2f}")

    def test_share_question_returns_part_to_whole_chart_from_cli(self):
        r = subprocess.run([sys.executable, str(HERE.parent / "search.py"), "share of land cover by class",
                            "-d", "chart", "--json"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        top = json.loads(r.stdout)["hits"][0]
        self.assertEqual((top["id"], top["intent"], top["max_parts"]), ("share-bar", "share", "6"))

    def test_land_change_uses_tiled_report(self):
        screen = blueprint.build_blueprint("land cover change", core.DATA_DIR)
        self.assertEqual(screen["layout"]["id"], "tiled-report")
        slots = {s["slot"]: s["widgets"] for s in screen["screen"]["slots"]}
        for name in ("verdict", "kpi-strip", "composition"):
            self.assertTrue(slots[name], name)
        self.assertFalse(any("fallback" in w for w in slots["list"]), slots["list"])
        self.assertEqual(screen["screen"]["unplaced"], [])
        self.assertEqual(self.chart_ids(screen), ["diverging-bar", "transition-flow", "ranked-bar"])

    @staticmethod
    def chart_ids(bp):
        return [c["chart"]["id"] if c["chart"] else None for c in bp["charts"]]

    def test_chart_plan_is_curated_per_question(self):
        rows = {r["id"]: r for r in core.load_rows("problem")}
        plan = lambda pid: self.chart_ids({"charts": blueprint.build_charts(rows[pid])})
        self.assertEqual(plan("maritime-awareness")[0], "symbol-map")
        self.assertEqual(plan("ground-deformation"), ["symbol-map", "line", "table"])
        self.assertEqual(plan("sar-wind-field"), ["wind-rose", None, "symbol-map"])
        self.assertEqual(plan("data-catalog"), ["table", None, None, None])
        self.assertEqual(plan("hazard-site-screening")[2], None)

    def test_plain_queries_about_tabs_reach_the_rules(self):
        for q, want in (("dashboard tabs", "B16"), ("keep selected object across tabs", "B17"),
                        ("bottom sheet tabs", "L09")):
            with self.subTest(query=q):
                self.assertEqual([h["id"] for h in core.search(q)["hits"]][:1], [want])

    def test_tab_plan_is_curated_per_question(self):
        rows = {r["id"]: r for r in core.load_rows("problem")}
        for pid, want in {
            "flood": ["Overview", "Impact", "Time series"],
            "oil-spill": ["Overview", "Likely source", "Forecast"],
            "surface-water-drought": ["Overview", "Time series", "Change analysis"],
            "deforestation": ["Overview", "Impact", "Drivers", "Time series", "Review"],
            "parcel-registry": ["Overview"],
        }.items():
            with self.subTest(problem=pid):
                self.assertEqual([t["name"] for t in blueprint.build_tabs(rows[pid])["tabs"]], want)
        flood = {t["name"]: [c and c["id"] for c in t["charts"]] for t in blueprint.build_tabs(rows["flood"])["tabs"]}
        self.assertEqual(flood, {"Overview": ["stat-compare", None], "Impact": ["table"], "Time series": ["line"]})


if __name__ == "__main__":
    unittest.main()
