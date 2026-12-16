"""map_lint.py: one failing (bad) and one passing (good) source per check."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent
SCRIPT = str(SCRIPTS / "map_lint.py")
PALETTES = SCRIPTS.parent / "data" / "palettes.csv"
sys.path.insert(0, str(SCRIPTS))
import map_lint  # noqa: E402


def rules(text, name="t.html"):
    return [(f["rule"], f["severity"]) for f in map_lint.lint_text(text, name)]


class Case(unittest.TestCase):
    def bad(self, rule, text, name="t.html", severity=None):
        got = rules(text, name)
        self.assertIn(rule, [r for r, _ in got], got)
        if severity:
            self.assertIn((rule, severity), got)

    def good(self, rule, text, name="t.html"):
        got = rules(text, name)
        self.assertNotIn(rule, [r for r, _ in got], got)


class TestAttribution(Case):
    def test_switched_off(self):
        self.bad("C01", "new maplibregl.Map({container: 'map', attributionControl: false});", "a.js", "high")

    def test_switched_off_then_compact(self):
        self.good("C01", "new maplibregl.Map({attributionControl: false});\n"
                         "map.addControl(new maplibregl.AttributionControl({compact: true}));", "a.js")

    def test_leaflet_tile_layer(self):
        self.bad("C01", "L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {maxZoom: 19}).addTo(map);", "a.js")
        self.good("C01", "L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', "
                         "{attribution: '&copy; OpenStreetMap contributors'}).addTo(map);", "a.js")

    def test_tile_source(self):
        self.bad("C01", "map.addSource('s2', {type: 'raster', tiles: ['https://x/{z}/{x}/{y}.png']});", "a.js", "medium")
        self.good("C01", "map.addSource('s2', {type: 'raster', tiles: ['https://x/{z}/{x}/{y}.png'], attribution: 'ESA'});", "a.js")
        self.good("C01", "map.addSource('d', {type: 'geojson', data: districts});", "a.js")

    def test_css_hides_attribution(self):
        self.bad("C01", ".maplibregl-ctrl-attrib { display: none; }", "a.css")
        self.good("C01", ".maplibregl-ctrl-attrib { font-size: 11px; }", "a.css")

    def test_css_hides_logo(self):
        self.bad("C02", ".mapboxgl-ctrl-logo { visibility: hidden }", "a.css")
        self.good("C02", ".mapboxgl-ctrl-logo { margin: 4px }", "a.css")

    def test_ignore_comment(self):
        self.good("C01", "// gis-lint: ignore[C01] attribution is in the page footer\n"
                         "new maplibregl.Map({attributionControl: false});", "a.js")


class TestPopups(Case):
    def test_set_html_with_attribute(self):
        self.bad("I10", "popup.setHTML(feature.properties.note);", "a.js", "high")
        self.bad("I10", "el.innerHTML = `<b>${f.properties.name}</b>`;", "a.js")
        self.bad("I10", "layer.bindPopup(feature.properties.desc);", "a.js")

    def test_text_or_sanitized(self):
        self.good("I10", "popup.setText(feature.properties.note);", "a.js")
        self.good("I10", "popup.setHTML(DOMPurify.sanitize(feature.properties.note));", "a.js")
        self.good("I10", "popup.setHTML('<b>Trusted template</b>');", "a.js")

    def test_personal_fields(self):
        self.bad("I11", "p.textContent = 'Owner: ' + feature.properties.owner + ' ' + feature.properties.phone;", "a.js", "high")
        self.bad("I11", "layout: {'text-field': ['get', 'email']}", "a.js")

    def test_personal_fields_gated_or_absent(self):
        self.good("I11", "if (user.hasRole('caseworker')) {\n  p.textContent = feature.properties.phone;\n}", "a.js")
        self.good("I11", "p.textContent = feature.properties.status;", "a.js")
        self.good("I11", "const row = { owner: 'Person One', phone: '555' };", "a.js")


class TestRamps(Case):
    JET = "'fill-color': ['interpolate', ['linear'], ['get', 'v'], 0, '#0000ff', 1, '#00ffff', 2, '#00ff00', 3, '#ffff00', 4, '#ff0000']"
    VIRIDIS = "'fill-color': ['interpolate', ['linear'], ['get', 'v'], 0, '#440154', 1, '#3b528b', 2, '#21918c', 3, '#5ec962', 4, '#fde725']"
    RDBU = "'fill-color': ['step', ['get', 'v'], '#ca0020', -1, '#f4a582', 0, '#f7f7f7', 1, '#92c5de', 2, '#0571b0']"

    def test_rainbow(self):
        self.bad("S08", self.JET, "a.js", "high")
        self.bad("S08", "colors: ['red', 'orange', 'yellow', 'green', 'blue', 'indigo']", "a.js")

    def test_perceptual_and_diverging(self):
        self.good("S08", self.VIRIDIS, "a.js")
        self.good("S08", self.RDBU, "a.js")

    def test_cvd_merge(self):
        # red vs green at the same lightness merges for protan and deutan
        self.bad("S09", "'circle-color': ['match', ['get', 'status'], 'ok', '#4daf4a', 'late', '#e3a30c', 'bad', '#c9a227', '#999999']", "a.js")
        self.bad("S09", "function getColor(d) { return d > 50 ? '#1a9850' : d > 20 ? '#8c8c3c' : d > 5 ? '#d73027' : '#d0d0d0'; }", "a.js")

    def test_cvd_safe(self):
        self.good("S09", self.VIRIDIS, "a.js")
        self.good("S09", "'circle-color': ['match', ['get', 't'], 'a', '#1b9e77', 'b', '#d95f02', 'c', '#7570b3', '#999999']", "a.js")

    def test_palette_data(self):
        rows = {r["id"]: r for r in map_lint.check_palettes(PALETTES)}
        bad_yes = [i for i, r in rows.items() if r["cvd_safe"] == "yes" and not r["passes"]]
        self.assertEqual(bad_yes, [])
        self.assertFalse(rows["ndvi"]["passes"])  # labelled cvd_safe=no, and the check agrees


class TestContrast(Case):
    def test_label_halo(self):
        self.bad("A06", "paint: {'text-color': '#777777', 'text-halo-color': '#555555', 'text-halo-width': 1}", "a.js", "high")
        self.good("A06", "paint: {'text-color': '#222222', 'text-halo-color': '#ffffff', 'text-halo-width': 1.5}", "a.js")

    def test_panel_text(self):
        self.bad("A06", ".legend { color: #9a9a9a; background-color: #ffffff; }", "a.css")
        self.good("A06", ".legend { color: #333333; background-color: #ffffff; }", "a.css")


class TestTime(Case):
    def test_wall_clock(self):
        self.bad("T10", "const from = start.format('YYYY-MM-DDTHH:mm:ss');", "a.js", "high")
        self.bad("T10", "format(d, \"yyyy-MM-dd'T'HH:mm:ss\")", "a.js")

    def test_with_zone_or_date_only(self):
        self.good("T10", "const from = start.utc().format('YYYY-MM-DDTHH:mm:ss[Z]');", "a.js")
        self.good("T10", "format(d, \"yyyy-MM-dd'T'HH:mm:ssXXX\")", "a.js")
        self.good("T10", "label.textContent = day.format('YYYY-MM-DD');", "a.js")


class TestFocusAndTargets(Case):
    def test_outline_removed(self):
        self.bad("A04", "<style>.panel button:focus { outline: none; }</style>", "a.html", "medium")
        self.bad("A04", "button { outline: 0 }", "a.css")

    def test_outline_replaced(self):
        self.good("A04", "button:focus { outline: none } button:focus-visible { outline: 2px solid #1a73e8 }", "a.css")

    def test_small_target(self):
        self.bad("A11", ".layer-toggle { width: 16px; height: 16px; }", "a.css", "medium")
        self.bad("A11", ".panel button { width: 32px; height: 32px; }", "a.css", "low")

    def test_large_target(self):
        self.good("A11", ".layer-toggle { min-width: 44px; min-height: 44px; }", "a.css")
        self.good("A11", ".legend-swatch-label { width: 12px; }", "a.css")  # not a control

    def test_style_inside_html_only(self):
        # an object literal in a script is not CSS
        self.good("A11", "<script>const button = { width: 10px };</script>", "a.html")


class TestMotion(Case):
    def test_fly_without_reduced_motion(self):
        self.bad("A13", "map.flyTo({center: c, zoom: 12});", "a.js", "medium")

    def test_fly_with_reduced_motion(self):
        self.good("A13", "const still = matchMedia('(prefers-reduced-motion: reduce)').matches;\n"
                         "still ? map.jumpTo({center: c}) : map.flyTo({center: c});", "a.js")

    def test_time_slider_autoplay(self):
        src = "play.onclick = () => { timer = setInterval(() => slider.stepUp(), 500); };"
        self.bad("A09", src, "a.js")
        self.bad("A13", src, "a.js")  # no pause either

    def test_time_slider_with_pause_and_reduced(self):
        self.good("A09", "if (!matchMedia('(prefers-reduced-motion: reduce)').matches) timer = setInterval(step, 500);\n"
                         "pause.onclick = () => clearInterval(timer);", "a.js")
        self.good("A13", "timer = setInterval(step, 500); pause.onclick = () => clearInterval(timer);"
                         " // prefers-reduced-motion handled in css", "a.js")

    def test_css_pulse(self):
        self.bad("A09", ".live-dot { animation: pulse 1s infinite; }", "a.css")
        self.good("A09", ".live-dot { animation: pulse 1s infinite; }\n"
                         "@media (prefers-reduced-motion: reduce) { .live-dot { animation: none; } }", "a.css")


class TestDrag(Case):
    def test_drag_only_swipe(self):
        self.bad("A05", "divider.addEventListener('pointermove', (e) => setSwipe(e.clientX));", "a.js", "medium")

    def test_swipe_with_keyboard(self):
        self.good("A05", "divider.addEventListener('pointermove', (e) => setSwipe(e.clientX));\n"
                         "divider.addEventListener('keydown', (e) => nudge(e.key));", "a.js")


class TestLegend(Case):
    LAYER = "map.addLayer({id: 'flood-depth', type: 'fill', source: 'f', paint: {'fill-color': ['step', ['get', 'd'], '#deebf7', 1, '#3182bd']}});"

    def test_missing(self):
        self.bad("S14", self.LAYER, "a.js", "low")

    def test_present(self):
        self.good("S14", self.LAYER + "\n<div class='legend' data-layer='flood-depth'></div>", "a.html")
        self.good("S14", self.LAYER + "\nlegend.add('flood-depth', 'Water depth (m)');", "a.js")

    def test_second_layer_not_named(self):
        two = self.LAYER + "\nmap.addLayer({id: 'roads-risk', type: 'line', source: 'r', paint: {'line-color': ['get', 'c']}});"
        got = map_lint.lint_text(two + "\nlegend.add('flood-depth', 'Water depth');", "a.js")
        self.assertEqual([f["message"] for f in got if f["rule"] == "S14"], ["No legend entry names layer 'roads-risk'"])

    def test_constant_colour_layer_needs_no_legend(self):
        self.good("S14", "map.addLayer({id: 'outline', type: 'line', source: 'b', paint: {'line-color': '#333'}});", "a.js")


class TestRampsFromPage(unittest.TestCase):
    """--ramps: colours read from a rendered legend (rgb() strings as getComputedStyle returns them)."""

    def test_rainbow_legend(self):
        got = map_lint.lint_ramps([{"name": "Wind legend", "colors": ["rgb(0, 0, 255)", "rgb(0, 255, 255)", "rgb(0, 255, 0)",
                                                                       "rgb(255, 255, 0)", "rgb(255, 0, 0)"]}])
        self.assertEqual([(f["rule"], f["file"]) for f in got], [("S08", "Wind legend")])

    def test_merging_classes(self):
        got = map_lint.lint_ramps([{"name": "status", "kind": "categorical", "colors": ["#4daf4a", "#e3a30c", "#c9a227"]}])
        self.assertEqual([f["rule"] for f in got], ["S09"])
        got = map_lint.lint_ramps([{"name": "same", "colors": ["#000002", "#000003"]}])
        self.assertIn("every viewer", got[0]["message"])

    def test_safe_legend_and_too_short(self):
        self.assertEqual(map_lint.lint_ramps([{"name": "viridis", "colors": ["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"]},
                                              {"name": "one", "colors": ["#ff0000"]},
                                              {"name": "junk", "colors": ["transparent", "var(--x)"]}]), [])

    def test_cli(self):
        bad = json.dumps([{"name": "jet", "colors": ["#0000ff", "#00ffff", "#00ff00", "#ffff00", "#ff0000"]}])
        r = subprocess.run([sys.executable, SCRIPT, "--ramps", "-", "--json"], input=bad, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, json.loads(r.stdout)[0]["rule"]), (1, "S08"))
        good = json.dumps([{"name": "blues", "colors": ["#eff3ff", "#bdd7e7", "#6baed6", "#3182bd", "#08519c"]}])
        r = subprocess.run([sys.executable, SCRIPT, "--ramps", "-"], input=good, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)
        r = subprocess.run([sys.executable, SCRIPT, "--ramps", "-"], input="{}", capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 2)


class TestTestFilesSkipped(unittest.TestCase):
    def test_directory_scan_skips_tests_unless_asked(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "map.test.ts").write_text("new maplibregl.Map({attributionControl: false});", encoding="utf-8")
            (Path(d) / "__tests__").mkdir()
            (Path(d) / "__tests__" / "x.js").write_text("popup.setHTML(feature.properties.note);", encoding="utf-8")
            (Path(d) / "map.ts").write_text("new maplibregl.Map({container: 'map'});", encoding="utf-8")
            self.assertEqual([f.name for f in map_lint.collect([d])], ["map.ts"])
            self.assertEqual(len(map_lint.collect([d], include_tests=True)), 3)
            self.assertEqual(len(map_lint.collect([Path(d) / "map.test.ts"])), 1)  # named directly: read


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, encoding="utf-8")

    def test_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.js"
            bad.write_text("new maplibregl.Map({attributionControl: false});", encoding="utf-8")
            good = Path(d) / "sub" / "good.js"
            good.parent.mkdir()
            good.write_text("new maplibregl.Map({container: 'map'});", encoding="utf-8")
            r = self.run_cli(str(bad), "--json")
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertEqual(json.loads(r.stdout)[0]["rule"], "C01")
            self.assertEqual(self.run_cli(str(good)).returncode, 0)
            self.assertEqual(self.run_cli(d).returncode, 1)  # directory scan finds bad.js

    def test_fail_on_low(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.js"
            f.write_text(TestLegend.LAYER, encoding="utf-8")
            self.assertEqual(self.run_cli(str(f)).returncode, 0)
            self.assertEqual(self.run_cli(str(f), "--fail-on", "low").returncode, 1)

    def test_missing_path_exits_2(self):
        self.assertEqual(self.run_cli("does-not-exist.html").returncode, 2)

    def test_palettes_mode(self):
        r = self.run_cli("--palettes", str(PALETTES))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("viridis-5", r.stdout)


if __name__ == "__main__":
    unittest.main()
