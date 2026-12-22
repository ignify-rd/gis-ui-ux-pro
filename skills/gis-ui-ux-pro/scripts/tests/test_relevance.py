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
        self.assertIn("verdict", slots)
        self.assertTrue(slots["composition"])
        self.assertEqual(screen["screen"]["unplaced"], [])
        self.assertIn("transition-flow", [c["chart"]["id"] for c in screen["charts"] if c["chart"]])


if __name__ == "__main__":
    unittest.main()
