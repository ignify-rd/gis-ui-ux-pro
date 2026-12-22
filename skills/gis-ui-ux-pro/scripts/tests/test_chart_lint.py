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

    def test_fail_on_low_and_stdin(self):
        hint = json.dumps(load(BAD)[16])
        self.assertEqual(self.run_cli("-", input=hint).returncode, 0)
        self.assertEqual(self.run_cli("-", "--fail-on", "low", input=hint).returncode, 1)


if __name__ == "__main__":
    unittest.main()
