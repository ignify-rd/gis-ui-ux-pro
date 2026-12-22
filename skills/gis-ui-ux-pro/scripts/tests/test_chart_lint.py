"""chart_lint.py: planted defects are all caught, the good set gives nothing."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
SCRIPT = str(SCRIPTS / "chart_lint.py")
BAD = HERE / "fixtures" / "charts-bad.json"
GOOD = HERE / "fixtures" / "charts-good.json"
sys.path.insert(0, str(SCRIPTS))
import chart_lint  # noqa: E402
from core import load_rows  # noqa: E402


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class TestChecks(unittest.TestCase):
    def test_every_planted_defect_and_nothing_else(self):
        for i, block in enumerate(load(BAD)):
            got = [f["rule"] for f in chart_lint.lint(block)]
            self.assertEqual(sorted(set(got)), block["expect"], f"block {i}: {chart_lint.lint(block)}")

    def test_good_set_is_clean(self):
        self.assertEqual(chart_lint.lint(load(GOOD)), [])

    def test_list_and_document_report_the_block_index(self):
        blocks = [{"type": "text"}, load(BAD)[0]]
        self.assertEqual([f["block"] for f in chart_lint.lint(blocks)], [1])
        self.assertEqual([f["block"] for f in chart_lint.lint({"blocks": blocks})], [1])

    def test_low_severity_hints(self):
        severities = {f["rule"]: f["severity"] for i in (16, 17) for f in chart_lint.lint(load(BAD)[i])}
        self.assertEqual(severities, {"G13": "low", "G02": "low"})

    def test_cited_rule_ids_exist(self):
        cited = set(re.findall(r"\b[A-Z]\d\d\b", Path(SCRIPT).read_text(encoding="utf-8")))
        self.assertTrue(cited)
        self.assertEqual(cited - {r["id"] for r in load_rows("rule")}, set())

    def test_spec_block_without_data_is_not_passed_silently(self):
        with self.assertRaises(ValueError):
            chart_lint.lint({"type": "chart", "chart": "bar", "source": "stats", "y": "area_ha"})


def bar(labels, values=None, **extra):
    rows = [{"name": n, "v": v} for n, v in zip(labels, values or range(1, len(labels) + 1))]
    if values is None:
        rows[0]["v"] = len(labels) + 1
    return {"type": "chart", "kind": "bar", "intent": "compare", "x": {"key": "name"}, "series": [{"key": "v"}], "rows": rows, **extra}


def line(rows, *keys):
    return {"type": "chart", "kind": "line", "x": {"key": "date"}, "series": [{"key": k} for k in keys],
            "rows": [{"date": f"2026-0{i}-01", **r} for i, r in enumerate(rows, 1)]}


def rules(block):
    return sorted({f["rule"] for f in chart_lint.lint(block)})


class TestRegressions(unittest.TestCase):
    def test_names_that_only_look_ordinal_are_still_ranked(self):
        for labels in (["Marina", "Market", "Junction"], ["Sundby", "Augusta", "Decks"],
                       ["High Street", "Low Field", "Small Bay"]):
            self.assertEqual(rules(bar(labels)), ["G08"], labels)

    def test_natural_orders_are_left_alone(self):
        for labels in (["Under 10", "Class 2", "Class 3"], ["Jan", "February 2026", "Mar 2026"],
                       ["Monday", "Tue", "Wednesday"], ["Low", "Medium density", "Very high"]):
            self.assertEqual(rules(bar(labels)), [], labels)

    def test_coverage_plotted_as_a_series_counts(self):
        rows = [{"vessels": 4, "scenes": 2}, {"vessels": 0, "scenes": 0}, {"vessels": 6, "scenes": 1}]
        self.assertEqual(rules(line(rows, "vessels", "scenes")), ["G14"])

    def test_plotted_observed_values_are_a_measure_not_coverage(self):
        for modelled in (1.2, 0):
            rows = [{"observed": o, "modelled": m} for o, m in ((3, 2.5), (0, modelled), (4, 3))]
            block = line(rows, "observed", "modelled")
            self.assertEqual(rules(block), [], modelled)
            self.assertEqual(rules({**block, "kind": "bar", "intent": "compare"}), [], modelled)
        rows = [{"area_ha": 4, "observed": True}, {"area_ha": 0, "observed": False}, {"area_ha": 5, "observed": True}]
        self.assertEqual(rules(line(rows, "area_ha", "observed")), ["G14"])

    def test_compound_ordinal_labels(self):
        for labels in (["Medium-high", "Low", "High"], ["Low (0-10)", "High (20-30)", "Medium (10-20)"],
                       ["Jan-2026", "Feb-2026", "Mar-2026"], ["Class A", "Class B", "Class C"]):
            self.assertEqual(rules(bar(labels)), [], labels)

    def test_camel_case_detection_names(self):
        for name, expected in (("vesselCount", ["G13"]), ("shipCount", ["G13"]), ("detectionCount", ["G13"]),
                               ("departmentsCount", []), ("DEPARTMENTS_COUNT", []), ("relationship", [])):
            self.assertEqual(rules(line([{name: v} for v in (3, 4, 5)], name)), expected, name)

    def test_more_coverage_names(self):
        for column, unobserved, seen in (("valid_fraction", 0, 0.9), ("clear_fraction", 0, 1),
                                         ("cloud_fraction", 1, 0.2), ("observed", False, True), ("observed", 0, 3)):
            rows = [{"area_ha": 4.5, column: seen}, {"area_ha": 0, column: unobserved}, {"area_ha": 5.5, column: seen}]
            self.assertEqual(rules(line(rows, "area_ha")), ["G14"], column)

    def test_single_series_share_bar_has_part_limits(self):
        for n in (1, 12):
            self.assertEqual(rules(bar([f"P{i}" for i in range(n)], [1] * n, intent="share")), ["G07"], n)
        self.assertEqual(rules(bar(["a", "b", "c"], intent="share")), [])
        self.assertEqual(rules(bar([f"b{i}" for i in range(12)], intent="distribution")), [])

    def test_detection_names_match_whole_words(self):
        rows = [{"departments_count": v} for v in (3, 4, 5)]
        self.assertEqual(rules(line(rows, "departments_count")), [])
        rows = [{"departed": v} for v in (3, 4, 5)]
        self.assertEqual(rules(line(rows, "departed")), ["G13"])

    def test_unknown_object_is_not_a_clean_pass(self):
        for doc in ({"detail": "Not Found"}, {}, {"type": "about:blank", "title": "Not Found"}):
            with self.assertRaises(ValueError, msg=doc):
                chart_lint.lint(doc)
        self.assertEqual(chart_lint.lint({"blocks": []}), [])
        self.assertEqual(chart_lint.lint({"type": "text"}), [])


class TestCli(unittest.TestCase):
    def run_cli(self, *args, **kw):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8", **kw)

    def test_exit_codes_and_json(self):
        r = self.run_cli(str(BAD), "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertTrue(json.loads(r.stdout))
        self.assertEqual(self.run_cli(str(GOOD), "--fail-on", "low").returncode, 0)
        self.assertEqual(self.run_cli("does-not-exist.json").returncode, 2)
        self.assertEqual(self.run_cli("-", input="not json").returncode, 2)

    def test_summary_counts_linted_blocks_and_rejects_other_json(self):
        r = self.run_cli("-", input=json.dumps({"blocks": [{"type": "text"}]}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("0 chart block(s) linted", r.stdout)
        self.assertIn("12 chart block(s) linted", self.run_cli(str(GOOD)).stdout)
        r = self.run_cli("-", input='{"detail": "Not Found"}')
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("not a block", r.stderr)

    def test_fail_on_low_and_stdin(self):
        hint = json.dumps(load(BAD)[16])
        self.assertEqual(self.run_cli("-", input=hint).returncode, 0)
        self.assertEqual(self.run_cli("-", "--fail-on", "low", input=hint).returncode, 1)


if __name__ == "__main__":
    unittest.main()
