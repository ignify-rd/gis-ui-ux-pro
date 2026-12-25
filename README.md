# gis-ui-ux-pro

A Claude Code skill for designing, building and reviewing the UI/UX of web maps, GIS dashboards and Earth-observation apps. It pairs a CSV knowledge base with a standard-library Python BM25 search script and a blueprint generator that turns a problem description ("flood mapping from Sentinel-1") into a dashboard design: layout, layers, palettes, widgets, temporal UI, interactions, alerts, pitfalls, a screen spec (regions with positions, sizes and widgets for desktop and phone, plus whole-screen states), a map signature (two visual directions plus a safe baseline) and a pre-delivery checklist.

It covers what generic UI skills don't: the map surface, cartography and color ramps, layers and legends, temporal comparison, EO specifics and map accessibility. Generic styling (fonts, brand colors, buttons) is left to `ui-ux-pro-max` / `impeccable`.

No dependencies beyond Python 3. Works on Windows (Git Bash, PowerShell) and POSIX. The optional layout checker needs Playwright.

## Install

### From a local path

```
/plugin marketplace add /path/to/gis-ui-ux-pro (Windows: `C:/path/to/gis-ui-ux-pro`)
/plugin install gis-ui-ux-pro@gis-ui-ux-pro
```

### From GitHub

```
/plugin marketplace add ignify-rd/gis-ui-ux-pro
/plugin install gis-ui-ux-pro@gis-ui-ux-pro
```

### Copy into a project

Copy `skills/gis-ui-ux-pro/` into any `.claude/skills/` directory (project or user level). Script paths in SKILL.md use `${CLAUDE_SKILL_DIR}`, so they work in both install modes. The two agents are not part of that folder; copy `agents/*.md` into the `.claude/agents/` directory at the same level as well. They look for the scripts in the project, then in `~/.claude/skills` and `~/.claude/plugins`.

## CLI usage

```bash
cd skills/gis-ui-ux-pro
python scripts/search.py "legend hidden layers" -d rule
python scripts/search.py "ndvi" -d palette -n 1 --full
python scripts/search.py "attribution control" -s leaflet
python scripts/search.py "vessel detection sentinel-1 ais" --blueprint
python scripts/search.py "citizen service requests by ward" --blueprint --intensity subtle
python scripts/search.py "tracking replay scrubber" -d direction -n 2
python scripts/search.py "flood mapping" --blueprint --persist -o ../my-app -p "Flood Watch"
```

```
search.py QUERY [-d rule|problem|palette|widget|layout|direction|smell|chart|tab]
                [-s mapbox-maplibre|leaflet|openlayers|deckgl|cesium|ogc] [-n 1..20] [--json] [--full]
search.py "<problem description>" --blueprint [--intensity subtle|balanced|bold] [--direction ID]
                [-f markdown|json] [--persist -o DIR -p NAME [--force]]
```

- Without `-d`, the domain is auto-detected (fallback `rule`).
- "No matches" exits 0 and suggests keywords. A `--blueprint` that matches no problem exits 1 and lists the problem ids.
- `--intensity` and `--direction` work only with `--blueprint` (otherwise exit 2); an unknown direction id exits 2 and lists the ids.
- `--persist` writes `gis-design/<slug>/BLUEPRINT.md` and never overwrites without `--force`.
- If `python` is not found, use `python3` or `py -3`.

### Map lint (static, stdlib)

Reads HTML, JS, TS, JSX/TSX, Vue, Svelte and CSS source (no browser) and flags map-specific defects with a rule id and `file:line`:

| Rule | Finds |
|---|---|
| C01, C02 | attribution switched off and not re-added, `L.tileLayer` or a raster/vector source with no attribution, CSS hiding attribution or the Mapbox logo |
| I10, I11 | feature attributes passed to `setHTML`, `innerHTML`, `bindPopup`...; personal fields (owner, phone, email...) shown with no role check nearby |
| S08, S09 | rainbow/jet ramps (hue sweep through warm, green and blue with unordered lightness); ramp classes that merge under protan, deutan or tritan simulation (Machado 2009, CIEDE2000 < 4) |
| A06 | label `text-color` on `text-halo-color`, and CSS text on its background, below 4.5:1 (3:1 for large text) |
| T10 | date-time format strings with no zone, e.g. `format('YYYY-MM-DDTHH:mm:ss')` |
| A04, A11 | focus outline removed with no `:focus-visible` replacement; controls under 24 px (medium) or 44 px (low) |
| A13, A09, A05 | `flyTo`/`easeTo`/`view.animate`, loops and infinite CSS animation with no `prefers-reduced-motion` path; timer playback with no pause; drag-only handlers with no keyboard or range input |
| S14 (low) | data-driven layers (`addLayer` with `get`/`interpolate`/`step`/`match`, deck.gl accessor colours) that no legend names |

```bash
python skills/gis-ui-ux-pro/scripts/map_lint.py src/            # or files; --json, --fail-on high|medium|low
python skills/gis-ui-ux-pro/scripts/map_lint.py --palettes skills/gis-ui-ux-pro/data/palettes.csv
```

Exit codes: `0` nothing at or above `--fail-on` (default `medium`), `1` findings, `2` bad arguments or unreadable input. Findings are candidates read from source; confirm them on the screen. Silence a deliberate one with `// gis-lint: ignore[I10] trusted template` on the same or previous line. `--palettes` reports the worst colour-vision distance per palette and exits 1 if a palette marked `cvd_safe=yes` merges. `--ramps FILE` (or `-` for stdin) grades colours read from a rendered page, `[{"name": "Legend (m/s)", "colors": ["rgb(68, 1, 84)", "..."], "kind": "ordered"}]`, for S08/S09, so a browser probe can grade the legend it actually sees. Directory scans skip test and story files; `--include-tests` reads them.

The in-page probes of `layout_check.py` (`PROBE`, `A11Y_JS`, `FOCUS_JS`, `MOTION_JS`) are plain JS functions in `NAME = r"""..."""` blocks, so a Playwright runner in another language can read and run them instead of copying them; the `skylia-qa` repo's `probes/map-qa.mjs` does this from Node.

### Layout check (optional)

Measures a running map screen in a headless browser at several widths and reports attribution or controls that are covered or off screen, floating panels that overlap, text below a minimum size, text cut off, sideways page scroll, and how much of the viewport the map keeps.

```bash
python -m pip install playwright && python -m playwright install chromium
python skills/gis-ui-ux-pro/scripts/layout_check.py http://localhost:5173/ --click "#open-chat" --screenshot ./shots
```

Options: `--sizes 1280x800,1440x900,1920x1080`, `--click SELECTOR` (repeatable, runs before measuring), `--settle MS` (wait up to this long for the network to go idle, default 15000), `--wait MS` (extra wait after that), `--wait-for SELECTOR`, `--min-font PX` (default 12), `--screenshot DIR`, `--json`, `--expect SELECTOR=TEXT`, `--expect-file JSON` (known totals, B10: `{"text": {"#kpi-open": 1234}, "js": [{"label": "features drawn", "expr": "map.queryRenderedFeatures({layers: ['req']}).length", "equals": 3}]}`, numbers compare numerically), `--a11y` (targets under 24x24 px without spacing, Tab stops with no visible focus, focus traps, animations still looping under `prefers-reduced-motion: reduce`). Exit codes: `0` no high/medium findings, `1` findings, `2` bad arguments, `3` Playwright missing, `4` the page or a selector failed. It reads the DOM only, so labels drawn in the map canvas need a look at the screenshot.

On a machine with several Pythons, use the one where `-c "import playwright.sync_api"` succeeds. Exit 3 or 4 means the page was not checked, not that it passed.

### Data profile and chart lint (stdlib)

```bash
python skills/gis-ui-ux-pro/scripts/data_profile.py results.csv    # columns, gaps, and the questions the table can answer
python skills/gis-ui-ux-pro/scripts/chart_lint.py report.json      # chart, ranking and composition blocks against the G rules, except G01, G03, G06, G12, G15, G17
```

Both read a file or `-` for stdin and take `--json`. `chart_lint.py` needs blocks with rows, not a spec without data; it exits 1 on findings at or above `--fail-on` (default `medium`). Both exit 2 on unreadable input.

## Agents

Both have no write or edit tool, are told not to change files, and return text. They also work as a plain prompt in a fresh session of another host.

| Agent | When | Give it | Returns |
|---|---|---|---|
| `gis-chart-editor` | before drawing | result tables, draft tiles or spec | per tile: question, message, keep / change / drop, rule id, missing data |
| `gis-dashboard-reviewer` | once the page runs | URL, approved mockup, data, machine-check output, round | verdict, four scores from 1 to 5, findings with evidence |

A page passes with no severe finding and every score at 4 or more. After 3 fix rounds the user decides. Machine checks block, the agents advise, the user approves.

## Data

All files live in `skills/gis-ui-ux-pro/data/`. Rule-like rows carry `evidence`: `sourced` (copied from the cited `source_url`) or `synth` (synthesized guidance, not a single-source fact).

| File | Domain / flag | Rows |
|---|---|---|
| `rules.csv` | `-d rule` | 162 (accessibility 14, controls 11, symbology 21, layers 10, interaction 16, temporal 10, eo 10, widgets 13, dashboard 19, charts 17, layout 12, performance 9) |
| `smells.csv` | `-d smell` | 34 (visible anti-pattern, the fix, rule ids) |
| `charts.csv` | `-d chart`, blueprint Chart plan | 20 (which chart answers a question, its limits, what to use instead) |
| `tabs.csv` | `-d tab`, blueprint Tab plan | 6 (base dashboard tabs: the question, the data it needs, what it does with the picked object) |
| `problems.csv` | `-d problem`, `--blueprint` | 31 (each with a dashboard contract) |
| `palettes.csv` | `-d palette` | 33 |
| `widgets.csv` | `-d widget` | 37 |
| `layouts.csv` | `-d layout` | 10 |
| `directions.csv` | `-d direction`, blueprint Signature | 12 |
| `stacks/mapbox-maplibre.csv` | `-s mapbox-maplibre` | 20 |
| `stacks/leaflet.csv` | `-s leaflet` | 13 |
| `stacks/openlayers.csv` | `-s openlayers` | 11 |
| `stacks/deckgl.csv` | `-s deckgl` | 17 |
| `stacks/cesium.csv` | `-s cesium` | 9 |
| `stacks/ogc.csv` | `-s ogc` (WMS/WFS/WMTS clients) | 8 |

Problem ids: object-detection, maritime-awareness, land-change, surface-water-drought, flood, ground-deformation, wildfire, deforestation, oil-spill, crop-health, urban-planning, infrastructure-network, disaster-response, air-quality-heat, fleet-tracking, site-suitability, demographic-choropleth, real-estate, public-health, mining, coastal-erosion, crime-mapping, service-requests, asset-survey, parcel-registry, enforcement-casework, data-catalog, vegetation-cover-admin, hazard-site-screening, weather-monitoring, sar-wind-field.

Direction ids: civic-paper, field-atlas, night-ops, signal-track, orbital-lightbox, newsroom-story, canvas-studio, analytic-glow, living-atmosphere, conservation-signal, urban-twin, heritage-atlas.

`references/quick-reference.md` (all rules) and `references/checklist.md` (audit checklist plus the smell table) are generated from `rules.csv` and `smells.csv`.

## Dashboard contract

Each problem carries a short contract: the question the screen answers at a glance (`glance_question`, `glance_answer`), what makes the numbers trustworthy (`trust`) and how users move through it (`flow`). The blueprint prints it as `## Dashboard contract (synth default)` after the key user questions (JSON: `contract`), and the validator checks that its widget references resolve and its rule ids exist. The `dashboard` rules B01-B09 back it: one primary question per screen, precision, readable time axes, one unit, numbers that reconcile, measured vs estimated vs forecast, back keeps place, feedback names its subject, review before publish. The review workflow compares a screen's actual glance, trust and flow with the contract before walking the checklist. New widgets: calendar-heatmap, detection-inspector, value-marker, aoi-summary-card; availability-date-picker shows per-date counts and a compare date.

## Honesty and salience QA

0.4 checks what a dashboard says, not only how the map is built. B10-B15 add known totals checked per widget against a fixed dataset, the blurred-screenshot salience test, one headline with wordless panels, honest deltas (one baseline, "was N" on small bases, colours by meaning, dashed partial periods), a monitoring view that fits one screen and one word per concept. S21 makes colour intensity grow toward the problem, I17 puts the action beside the flag, Y10 maps the monitoring sequence to zoom tiers (overview, zones, features) and D13 replaces gauges with bullet graphs. Widgets bullet-graph, segmented-share-bar and sparkline go with them, and `-d smell` finds a visible anti-pattern with its fix. `layout_check.py --preset monitor --screenshot DIR --blur --cvd deuteranopia,achromatopsia --expect "#kpi=3"` shoots 3440, 1440 and 375 wide, saves blurred and colour-vision copies, and flags expected numbers that are missing (B10).

## Tabs

One problem often needs several dashboard tabs, and which ones depends on the problem. `problems.csv` gives each key question a tab (`tab_ids`, by position): a base tab from `tabs.csv`, a tab of the problem's own (`+Likely source`), or none. The blueprint merges them into a `## Tab plan` (JSON: `tabs`), with the chart for each question, that the designer completes with the real data. Rules B16-B19 back it: one question per tab, the area, dates, filters and picked object follow across tabs, what was carried is shown, and a tab without enough data says so. `layout_check.py --click "<object row>" --click "<tab>" --expect "<object chip>=<name>"` checks it on the running page.

## Map signature

Map products tend to look alike. The skill gives each one a distinct but familiar look on the map side, in three layers:

- **Locked conventions** - control positions, standard interactions and icons, CVD-safe data ramps from `palettes.csv`, attribution. Never varied.
- **Signature zones** - basemap recipe, panel surface, type pair (open-licensed fonts), one accent, motion, marker grammar and exactly one hero element.
- **Intensity** - `subtle` (public and civic), `balanced` (ops and analyst tools), `bold` (pre-sales, story, events). Each problem has a default; `--intensity` overrides it.

The blueprint's Signature section suggests two directions plus a safe `subtle` baseline, the locked conventions, a token table, the hero element with variations, and a short user-test plan. All suggested fonts are SIL Open Font License. The signature never recolours data or moves controls, and removing it leaves a fully usable app. In Claude, the skill profiles the real data, runs a short discovery (at most 3 questions), presents the directions with text sketches, builds a mockup from the project's own components (or, when there are none, a single-file MapLibre + OpenFreeMap page), and checks the built page against it before delivering.

## Contributing

After editing any CSV, run from the repo root:

```bash
python skills/gis-ui-ux-pro/scripts/validate_data.py
python skills/gis-ui-ux-pro/scripts/build_reference.py
python skills/gis-ui-ux-pro/scripts/build_reference.py --check
python -m unittest discover -s skills/gis-ui-ux-pro/scripts/tests -v
```

One command runs everything (unit tests, data validation, palette colour-vision consistency and the review-sample regression) and exits non-zero on any failure:

```bash
python skills/gis-ui-ux-pro/scripts/selftest.py
python evals/check_review_sample.py   # just the regression: map_lint.py vs evals/samples/ANSWER_KEY.md
```

- Keep every row's `id` unique and its `keywords` in English.
- Mark a row `sourced` only when its content (including palette hex values) is copied from `source_url`; otherwise mark it `synth`.
- Keep `SKILL.md` under 300 lines; put detail in the data, not the skill body.

## Credits

Inspired by the `ui-ux-pro-max` skill (MIT): the CSV knowledge base plus BM25 search pattern and the query contract idea. The code here is written fresh. Data sources are cited per row in `source_url`; research notes are in `docs/research/`.

License: MIT (see `LICENSE`).
