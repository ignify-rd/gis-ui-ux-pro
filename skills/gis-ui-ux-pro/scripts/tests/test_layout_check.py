import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = str(HERE.parent / "layout_check.py")
PAGE = (HERE / "fixtures" / "layout.html").as_uri()
BAD = (HERE / "fixtures" / "a11y-bad.html").as_uri()
GOOD = (HERE / "fixtures" / "a11y-good.html").as_uri()
TOTALS = str(HERE / "fixtures" / "a11y-totals.json")
sys.path.insert(0, str(HERE.parent))
import layout_check  # noqa: E402


def playwright_ready():
    """Installed and importable (a broken install, e.g. without greenlet, counts as missing)."""
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except ImportError:
        return False


class TestLayoutCheckArgs(unittest.TestCase):
    """Argument parsing only: no browser."""

    def test_parse_expect(self):
        self.assertEqual(layout_check.parse_expect("#kpi .value=12"), ("#kpi .value", "12"))
        self.assertEqual(layout_check.parse_expect("[data-k=a] b=x=y"), ("[data-k=a] b", "x=y"))

    def test_parse_expect_needs_selector(self):
        with self.assertRaises(Exception):
            layout_check.parse_expect("=12")

    def test_preset_monitor(self):
        a = layout_check.parse_args([PAGE, "--preset", "monitor"])
        self.assertEqual(a.sizes, [(3440, 1440), (1440, 900), (375, 812)])

    def test_default_sizes_unchanged(self):
        a = layout_check.parse_args([PAGE])
        self.assertEqual(a.sizes, [(1280, 800), (1440, 900), (1920, 1080)])
        self.assertEqual((a.expect, a.blur, a.cvd), ([], False, []))

    def test_unknown_cvd_exits_2(self):
        r = subprocess.run([sys.executable, SCRIPT, PAGE, "--screenshot", "x", "--cvd", "greenish"],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)
        self.assertIn("deuteranopia", r.stderr)

    def test_blur_needs_screenshot(self):
        r = subprocess.run([sys.executable, SCRIPT, PAGE, "--blur"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)

    def test_a11y_off_by_default(self):
        a = layout_check.parse_args([PAGE])
        self.assertEqual((a.a11y, a.expect_file), (False, None))

    def test_expect_file_parsed(self):
        a = layout_check.parse_args([PAGE, "--expect-file", TOTALS])
        self.assertEqual(a.expect_file["text"], {"#kpi-open": 1234})
        self.assertEqual(a.expect_file["js"][0]["equals"], 3)

    def test_expect_file_rejects_bad_shape(self):
        with self.assertRaises(Exception):
            layout_check.load_expect_file(SCRIPT)  # not JSON


class TestKnownTotals(unittest.TestCase):
    """B10 comparison logic, no browser."""

    def test_numbers_match(self):
        self.assertTrue(layout_check.value_matches(1234, "1,234 open"))
        self.assertTrue(layout_check.value_matches("1 234", "Open: 1 234"))
        self.assertTrue(layout_check.value_matches(3, 3))
        self.assertTrue(layout_check.value_matches(12.5, "12.5 km²"))

    def test_numbers_differ(self):
        self.assertFalse(layout_check.value_matches(1234, "1,243 open"))
        self.assertFalse(layout_check.value_matches(3, 4))
        self.assertFalse(layout_check.value_matches(3, "no data"))
        self.assertFalse(layout_check.value_matches(3, "13"))

    def test_text_match(self):
        self.assertTrue(layout_check.value_matches("3 requests", "  3   requests today"))
        self.assertFalse(layout_check.value_matches("3 requests", "4 requests"))

    def test_number_must_lead_the_widget_text(self):
        # a KPI that reads '12 open · 3 overdue' does not show 3 as its total
        self.assertFalse(layout_check.value_matches(3, "12 open · 3 overdue"))
        self.assertFalse(layout_check.value_matches("3", "12 open · 3 overdue"))
        self.assertTrue(layout_check.value_matches(3, "3 open · 12 overdue"))
        self.assertTrue(layout_check.value_matches(1234, "Open: 1,234 of 5,000"))

    def test_text_match_stops_at_word_and_number_edges(self):
        self.assertFalse(layout_check.value_matches("3 requests", "13 requests"))
        self.assertFalse(layout_check.value_matches("3 requests", "3 requests_total"))
        self.assertFalse(layout_check.value_matches("3 requests", "23.3 requests"))
        self.assertTrue(layout_check.value_matches("3 requests", "Total: 3 requests."))
        self.assertTrue(layout_check.value_matches("3 requests", "3 requests"))


@unittest.skipUnless(playwright_ready(), "playwright not installed")
class TestA11yRuntime(unittest.TestCase):
    @staticmethod
    def run_page(page):
        r = subprocess.run([sys.executable, SCRIPT, page, "--sizes", "1280x800", "--wait", "0", "--settle", "0",
                            "--a11y", "--expect-file", TOTALS, "--json"], capture_output=True, text=True, encoding="utf-8")
        rep = json.loads(r.stdout)[0]
        return {(f["rule"], f["severity"]): f for f in rep["findings"]}

    @classmethod
    def setUpClass(cls):
        cls.bad = cls.run_page(BAD)
        cls.good = cls.run_page(GOOD)

    def rules(self, found):
        return {rule for rule, _ in found}

    def test_small_targets(self):
        self.assertIn(("A11", "medium"), self.bad)
        self.assertNotIn(("A11", "medium"), self.good)

    def test_focus_ring(self):
        self.assertIn("#zoom-layer", self.bad[("A04", "medium")]["message"])
        self.assertNotIn("A04", self.rules(self.good))

    def test_focus_trap(self):
        self.assertEqual(self.bad[("A03", "high")]["element"], "#trap")
        self.assertNotIn("A03", self.rules(self.good))

    def test_screen_reader_only_text_ignored(self):
        # the good page has 10px sr-only legend text and an sr-only checkbox: neither small text, cut text nor a target
        self.assertNotIn("type", self.rules(self.good))
        self.assertNotIn("D10", self.rules(self.good))

    def test_reduced_motion(self):
        self.assertIn("#live-dot", self.bad[("A09", "medium")]["message"])
        self.assertNotIn("A09", self.rules(self.good))

    def test_known_totals(self):
        self.assertIn("B10", self.rules(self.bad))  # messages per kind: test_known_totals_both_kinds
        self.assertNotIn("B10", self.rules(self.good))

    def test_known_totals_both_kinds(self):
        r = subprocess.run([sys.executable, SCRIPT, BAD, "--sizes", "1280x800", "--wait", "0", "--settle", "0",
                            "--expect-file", TOTALS, "--json"], capture_output=True, text=True, encoding="utf-8")
        msgs = [f["message"] for f in json.loads(r.stdout)[0]["findings"] if f["rule"] == "B10"]
        self.assertTrue(any("1,243" in m for m in msgs), msgs)
        self.assertTrue(any(m.startswith("features drawn: got 4") for m in msgs), msgs)


@unittest.skipUnless(playwright_ready(), "playwright not installed")
class TestAcrossTabs(unittest.TestCase):
    """The tab check of SKILL.md: set a filter, pick an object, change tab, expect both (B17, B18)."""

    @staticmethod
    def lost(query=""):
        page = (HERE / "fixtures" / "tabs.html").as_uri() + query
        r = subprocess.run([sys.executable, SCRIPT, page, "--sizes", "1280x800", "--wait", "200", "--settle", "0",
                            "--click", "#filter-2", "--click", "[data-id='1-2-25']", "--click", "#tab-time",
                            "--expect", "#chip-object=1-2-25", "--expect", "#chip-filter=block 2", "--json"],
                           capture_output=True, text=True, encoding="utf-8")
        return {f["element"] for f in json.loads(r.stdout)[0]["findings"] if f["rule"] == "B10"}

    def test_context_kept(self):
        self.assertEqual(self.lost(), set())

    def test_lost_object_and_hidden_filter_found(self):
        self.assertEqual(self.lost("?drop=1"), {"#chip-object", "#chip-filter"})


@unittest.skipUnless(playwright_ready(), "playwright not installed")
class TestBelowTheFold(unittest.TestCase):
    """Attribution off screen: a defect when nothing scrolls to it, info when the page scrolls to it."""

    @staticmethod
    def c01(name):
        page = (HERE / "fixtures" / name).as_uri()
        r = subprocess.run([sys.executable, SCRIPT, page, "--sizes", "375x812", "--wait", "0", "--settle", "0", "--json"],
                           capture_output=True, text=True, encoding="utf-8")
        return [(f["severity"], f["message"]) for f in json.loads(r.stdout)[0]["findings"] if f["rule"] == "C01"]

    def test_scrolls_to_map(self):
        self.assertEqual(self.c01("fold-scroll.html"), [("info", "Attribution is below the fold (reached by scrolling)")])

    def test_locked_page(self):
        self.assertEqual(self.c01("fold-locked.html"), [("high", "Attribution is off screen")])

    def test_scrolling_down_does_not_reach_a_sideways_hide(self):
        # left:-9999px with overflow-x hidden on a page that scrolls vertically
        self.assertEqual(self.c01("fold-offleft.html"), [("high", "Attribution is off screen")])

    def test_fixed_element_is_not_reached_by_scrolling(self):
        self.assertEqual(self.c01("fold-fixed.html"), [("high", "Attribution is off screen")])


@unittest.skipUnless(playwright_ready(), "playwright not installed")
class TestRuntimeMeasuring(unittest.TestCase):
    @staticmethod
    def run_page(name, *extra, size="375x812"):
        page = (HERE / "fixtures" / name).as_uri()
        r = subprocess.run([sys.executable, SCRIPT, page, "--sizes", size, "--wait", "0", "--settle", "0", "--json", *extra],
                           capture_output=True, text=True, encoding="utf-8")
        return json.loads(r.stdout)[0]["findings"]

    def test_shadow_dom_and_iframe_controls_are_not_a_focus_trap(self):
        found = self.run_page("a11y-shadow.html", "--a11y", size="1280x800")
        self.assertNotIn("A03", {f["rule"] for f in found}, found)

    def test_text_under_zero_size_wrappers_is_measured(self):
        found = self.run_page("type-contents.html")
        small = " ".join(f["message"] for f in found if f["rule"] == "type")
        self.assertIn("wrapped legend text", small)   # under display:contents
        self.assertIn("anchored legend text", small)  # under a 0x0 positioned anchor
        self.assertNotIn("hidden for sighted users", small)  # real sr-only text stays ignored

    def test_screenshots_are_taken_before_the_tab_walk(self):
        with tempfile.TemporaryDirectory() as d:
            for sub, extra in (("plain", []), ("walked", ["--a11y"])):
                self.run_page("a11y-scroll.html", "--screenshot", str(Path(d) / sub), *extra)
            plain = (Path(d) / "plain" / "layout-375x812.png").read_bytes()
            walked = (Path(d) / "walked" / "layout-375x812.png").read_bytes()
            self.assertEqual(plain, walked)  # the Tab walk scrolls the page to its last control


@unittest.skipUnless(playwright_ready(), "playwright not installed")
class TestLayoutCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run([sys.executable, SCRIPT, PAGE, "--sizes", "1280x800", "--wait", "0", "--json"],
                           capture_output=True, text=True, encoding="utf-8")
        cls.code = r.returncode
        cls.rep = json.loads(r.stdout)[0]
        cls.msgs = [(f["rule"], f["message"], f["element"]) for f in cls.rep["findings"]]

    def has(self, rule, text):
        return any(r == rule and text in m for r, m, _ in self.msgs)

    def test_exit_code_on_findings(self):
        self.assertEqual(self.code, 1)

    def test_map_share(self):
        self.assertEqual(self.rep["map"]["width"], 880)

    def test_attribution_covered(self):
        self.assertTrue(self.has("C01", "covered by #alert"), self.msgs)

    def test_control_covered_by_chat(self):
        self.assertTrue(self.has("L11", "Map control is covered by #chat"), self.msgs)

    def test_panels_overlap(self):
        self.assertTrue(self.has("L11", "Overlaps #legend"), self.msgs)

    def test_small_and_cut_text(self):
        self.assertTrue(self.has("type", "9px"), self.msgs)
        self.assertTrue(self.has("D10", "a very long"), self.msgs)

    def test_map_internals_not_reported_as_panels(self):
        self.assertFalse(any("maplibregl" in e for r, m, e in self.msgs if m.startswith("Overlaps")), self.msgs)

    def test_small_parts_and_library_text_ignored(self):
        self.assertFalse(any("thumb" in m + e for r, m, e in self.msgs), self.msgs)
        self.assertFalse(any("5 km" in m for r, m, e in self.msgs), self.msgs)

    def test_repeated_message_counted_once(self):
        tiny = [f for f in self.rep["findings"] if "tiny label" in f["message"]]
        self.assertEqual([f["count"] for f in tiny], [2])


if __name__ == "__main__":
    unittest.main()
