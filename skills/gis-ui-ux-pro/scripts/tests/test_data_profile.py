"""data_profile.py: column facts, data-quality notes and suggested charts."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
SCRIPT = str(SCRIPTS / "data_profile.py")
BAD = HERE / "fixtures" / "profile-bad.json"
GOOD = HERE / "fixtures" / "profile-good.csv"
sys.path.insert(0, str(SCRIPTS))
import data_profile  # noqa: E402
from core import load_rows  # noqa: E402


def profile(path):
    return data_profile.profile(*data_profile.read(str(path)))


def by_name(report):
    return {c["name"]: c for c in report["columns"]}


class TestProfile(unittest.TestCase):
    def test_bad_table_notes(self):
        cols = by_name(profile(BAD))
        self.assertEqual((cols["owner"]["type"], cols["owner"]["null_pct"], cols["owner"]["notes"]), ("empty", 100.0, ["all null"]))
        self.assertEqual(cols["area"]["type"], "mixed")
        self.assertTrue(cols["area"]["notes"][0].startswith("mixed types"))
        self.assertEqual(cols["sensor"]["notes"], ["constant"])
        self.assertEqual((cols["meta"]["type"], cols["meta"]["null_pct"]), ("nested", 50.0))
        self.assertEqual(cols["date"]["days"], 4)
        self.assertEqual(cols["date"]["notes"], ["gap 2026-05-11..2026-06-20 (40 days)"])

    def test_good_table_is_clean(self):
        report = profile(GOOD)
        self.assertEqual([(c["name"], c["notes"]) for c in report["columns"] if c["notes"]], [])
        types = {c["name"]: c["type"] for c in report["columns"]}
        self.assertEqual(types, {"vessel_id": "id", "date": "date", "berth": "string", "lon": "lon", "lat": "lat",
                                 "length_m": "integer", "confidence": "number"})
        self.assertEqual((by_name(report)["length_m"]["min"], by_name(report)["length_m"]["max"]), (77, 210))

    def test_suggestions_follow_the_shape_and_cite_real_charts(self):
        got = profile(GOOD)["suggestions"]
        charts = {r["id"]: r["intent"] for r in load_rows("chart")}
        self.assertTrue(all(charts[s["chart"]] == s["intent"] for s in got), got)
        self.assertEqual({s["chart"] for s in got},
                         {"line", "column-period", "ranked-bar", "share-bar", "value-list", "scatter", "symbol-map", "table"})
        self.assertNotIn("vessel_id", [c for s in got if s["chart"] != "table" for c in s["columns"]])

    def test_input_shapes(self):
        rows = [{"a": "2026-05-01T10:00:00Z", "b": 1}]
        for data in (rows, {"rows": rows}, {"columns": ["a", "b"], "rows": [["2026-05-01T10:00:00Z", 1]]},
                     {"columns": [{"key": "a"}, {"key": "b"}], "rows": rows}):
            report = data_profile.profile(*data_profile.parse(json.dumps(data)))
            self.assertEqual([(c["name"], c["type"]) for c in report["columns"]], [("a", "datetime"), ("b", "integer")], data)

    def test_only_id_names_are_ids(self):
        rows = [{k: i for k in ("pixels_valid", "humid", "paid", "grid", "vesselId", "zone_ID")} for i in (1, 2, 3)]
        types = {c["name"]: c["type"] for c in data_profile.profile(*data_profile.parse(json.dumps(rows)))["columns"]}
        self.assertEqual(types, {"pixels_valid": "integer", "humid": "integer", "paid": "integer", "grid": "integer",
                                 "vesselId": "id", "zone_ID": "id"})

    def test_more_id_spellings(self):
        names = ("OBJECTID", "objectid", "osmid", "vesselID")
        rows = [{k: i for k in names} for i in (1, 2, 3)]
        types = {c["name"]: c["type"] for c in data_profile.profile(*data_profile.parse(json.dumps(rows)))["columns"]}
        self.assertEqual(types, dict.fromkeys(names, "id"))

    def test_year_is_a_time_axis(self):
        report = data_profile.profile(*data_profile.parse("year,area_ha\n2023,4.5\n2024,5\n2025,7\n"))
        self.assertEqual(by_name(report)["year"]["type"], "year")
        got = {s["chart"]: s["columns"] for s in report["suggestions"]}
        self.assertEqual((got["line"], got["value-list"]), (["year", "area_ha"], ["area_ha"]))
        self.assertNotIn("scatter", got)

    def test_columns_that_are_not_a_list_exit_2(self):
        with self.assertRaises(ValueError):
            data_profile.parse('{"columns": 5, "rows": []}')

    def test_empty_table(self):
        report = data_profile.profile(*data_profile.parse("[]"))
        self.assertEqual((report["rows"], report["columns"], report["suggestions"]), (0, [], []))
        report = data_profile.profile(*data_profile.parse("a,b\n"))
        self.assertEqual([c["type"] for c in report["columns"]], ["empty", "empty"])
        self.assertEqual(report["suggestions"], [])


class TestCli(unittest.TestCase):
    def run_cli(self, *args, **kw):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8", **kw)

    def test_table_json_and_errors(self):
        r = self.run_cli(str(GOOD))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("10 rows", r.stdout)
        self.assertIn("ranked-bar", r.stdout)
        self.assertEqual(json.loads(self.run_cli(str(BAD), "--json").stdout)["rows"], 4)
        self.assertEqual(self.run_cli("-", input="[1, 2]").returncode, 2)
        self.assertEqual(self.run_cli("does-not-exist.csv").returncode, 2)


if __name__ == "__main__":
    unittest.main()
