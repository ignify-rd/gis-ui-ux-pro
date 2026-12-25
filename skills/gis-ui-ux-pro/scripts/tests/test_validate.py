import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import validate_data  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "data"


class TestValidate(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = Path(tmp.name) / "data"
        shutil.copytree(FIX, d)
        p = d / rel
        text = p.read_text(encoding="utf-8-sig")
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")
        return d

    def one_error(self, d, needle):
        errs = validate_data.validate(d)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn(needle, errs[0])

    def test_fixtures_valid(self):
        self.assertEqual(validate_data.validate(FIX), [])

    def test_glance_question_needs_question_mark(self):
        d = self.mutated("problems.csv", "Where is water rising now?", "Where is water rising now")
        self.one_error(d, "problems.csv [flood-monitoring] glance_question")

    def test_glance_unknown_widget(self):
        d = self.mutated("problems.csv", "[W-01] gauge levels", "[W-99] gauge levels")
        self.one_error(d, "problems.csv [flood-monitoring] glance_answer")

    def test_glance_widget_not_in_widgets(self):
        d = self.mutated("problems.csv", "[W-01] gauge levels", "[W-02] gauge levels")
        self.one_error(d, "problems.csv [flood-monitoring] glance_answer")

    def test_trust_needs_three_items(self):
        d = self.mutated("problems.csv", ";as-of per gauge;unit m", ";as-of per gauge")
        self.one_error(d, "problems.csv [flood-monitoring] trust")

    def test_flow_needs_four_steps(self):
        d = self.mutated("problems.csv", ";export → file named", "")
        self.one_error(d, "problems.csv [flood-monitoring] flow")

    def test_flow_step_needs_arrow(self):
        d = self.mutated("problems.csv", "export → file named", "export file named")
        self.one_error(d, "problems.csv [flood-monitoring] flow")

    def test_contract_unknown_rule(self):
        d = self.mutated("problems.csv", "gauge source (L-01)", "gauge source (Z-99)")
        self.one_error(d, "problems.csv [flood-monitoring] trust")

    def test_contract_rule_not_linked(self):
        d = self.mutated("problems.csv", "L-01;Y-01", "Y-01")
        self.one_error(d, "problems.csv [flood-monitoring] trust")

    def test_missing_column(self):
        d = self.mutated("palettes.csv", ",cvd_safe,", ",cvd,")
        errs = validate_data.validate(d)
        self.assertEqual(len(errs), 1, errs)
        self.assertIn("palettes.csv", errs[0])
        self.assertIn("cvd_safe", errs[0])

    def test_duplicate_id(self):
        d = self.mutated("widgets.csv", "W-02,", "W-01,")
        self.one_error(d, "W-01")

    def test_bad_severity(self):
        d = self.mutated("rules.csv", ",critical,", ",urgent,")
        self.one_error(d, "A-01")
        d = self.mutated("stacks/mapbox-maplibre.csv", ",medium,", ",meh,")
        self.one_error(d, "MB-02")

    def test_stack_category_unchecked(self):
        d = self.mutated("stacks/mapbox-maplibre.csv", ",layers,", ",controls,")
        self.assertEqual(validate_data.validate(d), [])

    def test_ragged_row_reports_not_raises(self):
        d = self.mutated("rules.csv", "T-01,temporal,Time slider shows range,time slider range playback,Label start and end dates,Unlabeled scrubbers,Context for the time window,low,synth,,,,",
                         "T-01,temporal")
        errs = validate_data.validate(d)
        self.assertTrue(errs)
        self.assertTrue(all("T-01" in e or "rules.csv" in e for e in errs))

    def test_bad_evidence(self):
        d = self.mutated("palettes.csv", ",synth,\nP-DIV", ",guess,\nP-DIV")
        self.one_error(d, "P-SEQ")

    def test_sourced_without_url(self):
        d = self.mutated("palettes.csv", ",sourced,https://example.org/src", ",sourced,")
        self.one_error(d, "P-DIV")

    def test_bad_hex(self):
        d = self.mutated("palettes.csv", "#6BAED6", "#12345G")
        self.one_error(d, "P-SEQ")

    def test_dangling_reference(self):
        d = self.mutated("problems.csv", "L-01;Y-01", "L-01;Y-99")
        self.one_error(d, "Y-99")
        d = self.mutated("problems.csv", ",LY-02,", ",LY-77,")
        self.one_error(d, "LY-77")
        d = self.mutated("problems.csv", ",P-DIV,", ",P-NOPE,")
        self.one_error(d, "P-NOPE")
        d = self.mutated("widgets.csv", ",T-01,", ",T-99,")
        self.one_error(d, "T-99")

    def test_bad_intensity_default(self):
        d = self.mutated("problems.csv", ",balanced", ",loud")
        self.one_error(d, "intensity_default")

    def test_unknown_direction_ref(self):
        d = self.mutated("problems.csv", "night-ops;story-bold", "night-ops;story-bold;nope")
        self.one_error(d, "unknown direction id 'nope'")

    def test_intensity_range_must_include_default(self):
        d = self.mutated("directions.csv", "balanced,balanced,", "balanced,subtle,")
        self.one_error(d, "intensity_range")

    def test_intensity_range_must_be_contiguous(self):
        d = self.mutated("directions.csv", "subtle;balanced,deformation-insar;ndvi-vegetation",
                         "subtle;bold,deformation-insar;ndvi-vegetation")
        self.one_error(d, "intensity_range")

    def test_fits_problems_unknown(self):
        d = self.mutated("directions.csv", "night-ops,night-ops,calm,balanced,balanced,flood-monitoring",
                         "night-ops,night-ops,calm,balanced,balanced,flood-monitoring;nope")
        self.one_error(d, "unknown problem id")

    def test_problem_needs_direction(self):
        d = self.mutated("problems.csv", "night-ops;story-bold,balanced", ",balanced")
        errs = validate_data.validate(d)
        self.assertTrue(any("direction_ids: empty" in e for e in errs), errs)

    def test_intensity_default_needs_supporting_direction(self):
        # flood-monitoring links night-ops and story-bold, neither has subtle
        d = self.mutated("problems.csv", "night-ops;story-bold,balanced", "night-ops;story-bold,subtle")
        self.one_error(d, "intensity_default")

    def test_fits_problems_symmetry(self):
        d = self.mutated("directions.csv", "flood-monitoring,", ",")
        self.one_error(d, "missing 'flood-monitoring'")
        d = self.mutated("directions.csv", "subtle;balanced,deformation-insar;ndvi-vegetation",
                         "subtle;balanced,deformation-insar;ndvi-vegetation;flood-monitoring")
        self.one_error(d, "does not link 'civic-paper'")


    def test_unknown_widget_slot(self):
        d = self.mutated("widgets.csv", "timeline;panel", "timeline;nowhere")
        self.one_error(d, "unknown slot 'nowhere'")

    def test_smell_unknown_rule(self):
        d = self.mutated("smells.csv", "the colour,A-01", "the colour,A-99")
        self.one_error(d, "smells.csv [M-01] rule_ids")

    def test_unknown_layout_slot(self):
        d = self.mutated("layouts.csv", "panel: left, 320px", "pannel: left, 320px")
        self.one_error(d, "unknown slot 'pannel'")

    def test_bad_chart_row(self):
        d = self.mutated("charts.csv", "trend,4,", "trend,four,")
        self.one_error(d, "charts.csv [CH-01] max_series")
        d = self.mutated("charts.csv", ",trend,", ",mood,")
        self.one_error(d, "charts.csv [CH-01] intent")
        d = self.mutated("charts.csv", ",L-01,", ",L-99,")
        self.one_error(d, "charts.csv [CH-01] rule_ids")

    def test_problem_chart_ids(self):
        d = self.mutated("problems.csv", ",CH-01,", ",CH-99,")
        self.one_error(d, "problems.csv [flood-monitoring] chart_ids: unknown chart id 'CH-99'")
        d = self.mutated("problems.csv", ",CH-01,", ",CH-01;,")
        self.one_error(d, "problems.csv [flood-monitoring] chart_ids: 2 entries for 1")

    def test_problem_tab_ids(self):
        for cell, msg in (("nowhere", "unknown tab id 'nowhere'"),
                          ("overview;", "2 entries for 1 user_questions"),
                          ("+", "'+' needs a name"),
                          ("+change analysis", "'+change analysis' is the base tab 'change'")):
            with self.subTest(cell=cell):
                d = self.mutated("problems.csv", ",CH-01,overview,", f",CH-01,{cell},")
                self.one_error(d, f"problems.csv [flood-monitoring] tab_ids: {msg}")
        d = self.mutated("problems.csv", ",CH-01,overview,", ",CH-01,+Likely source,")
        self.assertEqual(validate_data.validate(d), [])

    def test_bad_tab_row(self):
        d = self.mutated("tabs.csv", "on the map,change,", "on the map,nowhere,")
        self.one_error(d, "tabs.csv [overview] leads_to: unknown tab id 'nowhere'")
        d = self.mutated("tabs.csv", ",L-01,", ",L-99,")
        self.one_error(d, "tabs.csv [overview] rule_ids")


if __name__ == "__main__":
    unittest.main()
