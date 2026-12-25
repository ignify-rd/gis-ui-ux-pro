## 0.7.0 - 2026-12-25

### Added

- Dashboard tabs: `data/tabs.csv` (6 base tab types with the question, the data they need and what they do with the picked object), `-d tab`, and `problems.csv` column `tab_ids` (one entry per key question: a base tab, `+Name` for a tab of the problem's own, or empty). The blueprint prints a Tab plan after the contract, with the chart for each question (JSON: `tabs`), and the validator checks the column.
- Rules B16-B19 (162 total): one question per tab, context follows across tabs, carried context is shown, a tab without enough data says so. Smells M32-M34 (34 total).
- SKILL.md: the design workflow completes the Tab plan before any UI, and the QA step picks an object, changes tab and expects the same object and filters. `gis-dashboard-reviewer` opens every tab with an object picked; a filter that still acts on another tab unseen is severe.
- `evals/scenarios.md` scenario 9: the tabs of an oil spill dashboard without a drift model.

### Changed

- Plugin and marketplace version 0.7.0.

### Fixed

- B12 allows one sentence per screen, a headline computed from the data and filters on screen. It asked for zero sentences, against the `tiled-report` verdict and the reviewer agent, which marks a page down when no sentence states the conclusion. Smell M04 and the words audit in SKILL.md follow.

## 0.6.0 - 2026-12-22

### Added

- Chart knowledge: `data/charts.csv` (20 chart types by question, with limits and a fallback), `-d chart`, rule category `charts` with G01-G17 (158 rules total), smells M25-M31 (31 total), layout `tiled-report` (10 total). Each playbook question names its chart, and the blueprint prints a Chart plan.
- `scripts/data_profile.py`: profiles a result table (types, empty and constant columns, dates and gaps) and lists the questions it can answer.
- `scripts/chart_lint.py`: checks chart, ranking and composition blocks against the chart rules; `--json`, `--fail-on`.
- Agent `gis-chart-editor`: keep, change or drop per planned tile, from the real data, with rule ids and missing data.
- Agent `gis-dashboard-reviewer`: grades the running page from screenshots at three sizes against the approved mockup and the data; four scores with anchors, graded examples, evidence required, at most 3 fix rounds.
- `evals/scenarios.md` scenario 8: the reviewer on a dashboard with known faults.

### Changed

- SKILL.md design workflow: starts from a profile of the real data; mockups use the project's own components and real results, and invented data only when nothing exists, labelled; the built page is compared with the approved mockup; machine checks block, agents advise, the user approves; a `layout_check.py` that could not run is not a pass.
- Plugin and marketplace version 0.6.0.

## 0.5.0 - 2026-12-17

### Added

- Problem `sar-wind-field` (SAR ocean wind field, 31 problems total) with dashboard contract; linked from directions night-ops, orbital-lightbox and living-atmosphere.
- `map_lint.py` (stdlib, no browser): static map checks with rule id and `file:line` for C01/C02 attribution off or hidden, I10 attributes as HTML, I11 personal fields in popups, S08 rainbow ramps, S09 ramp classes merging under protan/deutan/tritan simulation, A06 label-halo and panel contrast, T10 zone-less date-time formats, A04 removed focus outlines, A11 small controls, A13/A09 motion with no reduced-motion path or pause, A05 drag-only handlers, S14 (low) data-driven layers no legend names. `--json`, `--fail-on`, inline `gis-lint: ignore[RULE]`; `--palettes` checks `palettes.csv` and fails if a `cvd_safe=yes` palette merges.
- `layout_check.py --a11y`: targets under 24x24 px without spacing (A11, low under 44 px on phone widths), Tab stops with no visible focus (A04), focus traps (A03), animations still looping under `prefers-reduced-motion: reduce` (A09). `--expect-file JSON`: known totals per widget text and per JS expression such as rendered feature counts (B10), compared numerically ("1,234" = 1234). Defaults unchanged.
- `evals/check_review_sample.py`: regression that runs `map_lint.py` on `evals/samples/review-sample.html` and grades it with `ANSWER_KEY.md` (all planted defects with rule id and line, no unexpected high/medium finding), printing PASS/FAIL per defect.
- `scripts/selftest.py`: one command for unit tests, data validation, palette colour-vision consistency and the review-sample regression; exits 1 on any failure.
- SKILL.md: pre-delivery QA starts with `map_lint.py`, uses `--expect-file` for known totals and `--a11y` with the monitor shots; the review workflow runs `map_lint.py` before reading code by hand.
- `map_lint.py --ramps JSON|-`: S08/S09 on colour ramps read from a rendered page (legend swatches, gradient stops as `rgb()`), so a browser probe in another tool can grade the legend it sees. `--include-tests`: directory scans now skip `*.test.*`, `*.spec.*`, `*.stories.*`, `__tests__`, `__mocks__`, `e2e` and `cypress` by default (their fixtures hold made-up colours).
- The in-page probes of `layout_check.py` (`PROBE`, `A11Y_JS`, `FOCUS_JS`, `MOTION_JS`) are written so another Playwright runner can read and run them; the `skylia-qa` map probe does, in Node.

### Changed

- Plugin and marketplace version 0.5.0.

### Fixed

- `layout_check.py` exits 3 (and its browser tests skip) when Playwright is installed but cannot import, e.g. without `greenlet` on 32-bit Windows Python, instead of crashing with a traceback.
- Found by running the checks on a live map app: the Tab walk no longer reports a focus trap when several stops share a name (tab links with the same classes; stops now compare by a per-element key). Screen-reader-only text (`sr-only`: 1 px box, `clip`, `clip-path: inset(50%)`) is no longer small or cut-off text, and visually hidden inputs are no longer touch targets. Attribution or a control off screen because the page or a panel scrolls to it (a map below the fold on a phone) is info, not a high C01/C04; off screen with nothing to scroll stays high. Each fix has a passing and a failing fixture.
- S09 says "for every viewer" when two classes merge even with normal colour vision.
- Review of the first `map_lint.py` / `--a11y` commit, each with a failing-then-passing test:
  - `map_lint.py`: a directory scan no longer reads 0 files when the scan root sits under `build`, `dist`, `vendor` ...; I10 reads `innerHTML =` / `outerHTML =` assignments over several lines (template literals); a `:focus-visible { outline: none }` rule no longer counts as the focus replacement (A04); polling and "updated N min ago" timers and hover or coordinate `mousemove` handlers no longer raise A09/A13/A05 (a timer must drive something that moves, a move handler needs a pointer-down in the file or a swipe/slider on its line); every `flyTo` / timer / move handler is examined, not only the first; `colors`, `palette` and `scheme` arrays are ordered ramps only with a ramp signal or in spectrum order, so a categorical set is no rainbow (S08) and a theme or 13+ entry sampled ramp is no merge (S09); C01 looks for the re-added attribution control in every scanned file and knows `ol.control.Attribution` and `L.tileLayer(url, opts)`; I11 matches `phone_number`, `emailAddress` ... and `.get('email')` only on feature-like objects; line numbers and `ignore` comments no longer drift on U+2028, form feed and CRLF.
  - `layout_check.py`: the Tab walk follows focus into shadow roots and same-origin iframes (no false A03); off screen is "reached by scrolling" only when a scroller can scroll that way and holds the element (`left:-9999px` with `overflow-x: hidden`, or `position: fixed`, stay high); `sr-only` is decided by the text's own box or a clipping ancestor, so `display: contents` and zero-size anchors no longer hide small text; B10 compares the first number of a widget text and whole phrases ("3 requests" is not in "13 requests"); screenshots are taken before the Tab walk, which scrolls the page.

Ideas for the audit flow (static detector before browser evidence, findings as candidates, inline ignores) come from the `impeccable` skill; the checks here are map-specific and written in our own words.

## 0.4.0 - 2026-11-18

### Added

- Rules (141 total): B10 known totals checked per widget, B11 the eye lands on the problem, B12 wordless panels, B13 honest deltas, B14 the monitoring view fits one screen, B15 one word per concept, S21 intensity grows toward the problem, I17 action beside the flag, Y10 zoom tiers follow the monitoring sequence, D13 bullet graph instead of a gauge.
- Widgets (37 total): bullet-graph, segmented-share-bar, sparkline.
- Smell domain: `data/smells.csv` (24 rows: smell, fix, rule ids), `-d smell`, auto-detected on "smell" or "anti pattern", validated rule ids, and a Smells table at the end of `references/checklist.md`.
- `layout_check.py`: `--preset monitor` (3440x1440, 1440x900, 375x812), `--blur` and `--cvd` extra screenshots, `--expect SELECTOR=TEXT` (high B10 finding when missing). Defaults unchanged.
- SKILL.md: the design workflow makes the contract concrete (numbers, numeric problem rules, actions, a fixture with expected answers, zoom tiers); a pre-delivery QA step (known totals, words audit, salience, monitor shots, smells); reviews open with a verdict and what works, and order findings within a severity by honesty, then salience, hierarchy, words, smells, polish.

### Changed

- D01 points to B13, B05 to B10; kpi-tile cites B12/B13, calendar-heatmap S21.
- Plugin and marketplace version 0.4.0.

Ideas for the honesty and salience checks come from the MIT-licensed dashboard-design skill; the rules here are written for map screens in our own words and cite primary sources where they state the rule.

## 0.3.0 - 2026-11-17

### Added

- Dashboard contract: `problems.csv` columns `glance_question`, `glance_answer`, `trust`, `flow`, filled for all 30 problems (synth). The blueprint renders `## Dashboard contract (synth default)` after Key user questions; JSON blueprints gain a `contract` object. The validator checks the contract (widget references resolve, cited rule ids exist and link back, formats).
- Rule category `dashboard` with B01-B09: one primary question per screen, precision, readable time axes, one unit across the screen, numbers that reconcile, measured vs estimated vs forecast, back keeps place, feedback names its subject, review before publish. The T08 checklist is filled.
- Widgets (34 total): calendar-heatmap, detection-inspector, value-marker, aoi-summary-card. `availability-date-picker` shows per-date counts and a compare date.
- Problems (30 total): hazard-site-screening, weather-monitoring.
- SKILL.md: rule priority row 9 `dashboard`; design workflow step 2 presents the contract first; the review workflow compares the screen's actual glance, trust and flow with the contract before the checklist.

### Changed

- D09 applies to any list; I04 covers tooltips.
- Keyword fixes: VHR ship detection matches object-detection, drinking-water lakes match surface-water-drought. The relevance test supports `top1` and `min_margin`.
- Review workflow: cite a B rule only when the screen visibly shows the defect; B05-B08 state when they apply. S05 covers binning a continuous index into named classes (very low to very high) without stating method and breaks.
- Plugin and marketplace version 0.3.0.

## 0.2.3 - 2026-11-17

### Changed

- `layout_check.py` is quieter on real apps: it waits for the network to go idle before measuring (`--settle MS`, default 15000, `0` skips), so labels are measured after the map has placed them; only floating boxes of at least 48x48 px count as panels for overlap (slider thumbs and badges no longer report); text inside the map library's own controls (scale bar) is not flagged for size; a message repeated on many elements is one finding with a count (`count` in JSON, `(xN)` in text).

## 0.2.2 - 2026-11-17

### Added

- `scripts/layout_check.py` (optional, needs Playwright): opens a running map screen at several widths, optionally clicks to open panels, and reports attribution or map controls covered or off screen (C01, C02, L11, C04), overlapping floating panels (L11), text below `--min-font`, cut-off text (D10), sideways page scroll and the map's share of the viewport. Text or JSON output, optional screenshots. The review workflow in SKILL.md runs it when the app is running locally.

## 0.2.1 - 2026-11-16

### Added

- Blueprint "Screen spec" section after Widgets: a region table (region, position, size, widgets it holds) for desktop and phone, map-control corners and legend placement, and five whole-screen states (first load, no results, layer error, stale/offline, feature selected) with rule ids. JSON blueprints gain a `screen` object.
- `layouts.csv` columns `slots` and `mobile_slots` (`region: position, size`); `widgets.csv` column `slot` (preferred regions in order). Widgets with no preferred region in a layout go to the first content region and are marked "(fallback)"; on phones, regions the layout lacks fall back to the sheet, panel, list, charts or narrative, and anything left is listed as "No phone region for". A tablet line (768-1023 px) and a legend-above-the-sheet rule are included. The validator rejects unknown region names; a test checks every playbook places all its widgets on desktop and phone.
- SKILL.md: how to work with ui-ux-pro-max (who owns the shell vs the map region, conflict rules, intensity ↔ variance/motion/density dial mapping).

### Changed

- A problem's `widgets` item that is an exact widget id now resolves to that widget before BM25 search.
- `parse_kv` moved to `core.py` (still importable from `blueprint`).

## 0.2.0 - 2026-11-16

### Added

- Map signature system: `data/directions.csv` with 12 directions (civic-paper, field-atlas, night-ops, signal-track, orbital-lightbox, newsroom-story, canvas-studio, analytic-glow, living-atmosphere, conservation-signal, urban-twin, heritage-atlas), each with basemap/surface/motion/marker recipes, an open-licensed type pair, one hero element, locked conventions, variation axes and pitfalls. Directions reference palette ids only and never define data ramps.
- `-d direction` domain; `--intensity subtle|balanced|bold` and `--direction <id>` for `--blueprint` (exit 2 without `--blueprint`; an unknown direction exits 2 and lists the ids).
- Blueprint "Signature" section before the checklist: audience and intensity with the reason (default for the problem with its audience, or override), two directions plus a safe `subtle` baseline that differs from both (or the primary with its signature removed), locked conventions with the direction's own must-keeps under a separate heading, token table, hero element with variations, and a user-test plan. JSON blueprints gain a `signature` object (`intensity_reason`, `locked`, `direction_keeps`).
- Validator: every direction `intensity_range` must be contiguous in subtle, balanced, bold.
- `problems.csv` columns `direction_ids` and `intensity_default`; 6 new playbooks: service-requests, asset-survey, parcel-registry, enforcement-casework, data-catalog, vegetation-cover-admin (28 problems).
- 19 new rules (122 total), including UTC time filters (T10), popups as text not HTML (I10), personal data by role (I11), export map elements (D11), case workflow with audit (D12), reduced motion for the camera (A13), glass panels (A14), signature never changes data encoding (S19), designed dark basemaps (S20) and command bar beside search (I16).
- 8 new widgets (30 total): data-import, raster-display, query-builder, admin-drilldown, feature-editor, case-workflow, sync-status, ai-command.
- Stack guides `-s cesium` (9 rows) and `-s ogc` (8 rows, WMS/WFS/WMTS clients).
- SKILL.md designer workflow: discovery (at most 3 questions), two directions plus a safe baseline with text sketches, optional visual mock (`impeccable` hand-off or a single MapLibre + OpenFreeMap HTML file with visible attribution), self-critique, and a 5-line summary output style.
- Trigger queries: 3 should-trigger (signature/visual direction for map apps) and 2 should-not-trigger (brand identity, marketing site theme).

### Changed

- Domain auto-detect now normalizes plurals (colors -> color, colormaps/palettes -> palette).
- `histogram-class-breaks` and `export-report` widgets extended instead of adding new widgets.
- S14 (legend reflects what is drawn) severity medium -> high.
- D02 (data freshness) now also covers offline sync and unsynced edits; its evidence is now `synth`.
- Plugin and marketplace version 0.2.0; README data table and install from `ignify-rd/gis-ui-ux-pro`.

## 0.1.0 - 2026-11-14

- Add `SKILL.md` (frontmatter `name` + `description`, workflows, query contract, worked example), plugin manifests (`.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`) and `README.md`.
- `claude plugin validate . --strict` passes. The marketplace manifest has a `metadata.description` to clear the strict-mode warning. The plugin-directory icon check (ICON_MISSING) is advisory and does not affect the result.
- Knowledge base: 250 rows in 9 files (rules 103, problems 22, palettes 33, widgets 22, layouts 9, stacks 61: mapbox-maplibre 20, deckgl 17, leaflet 13, openlayers 11). 46 tests pass.
- Evals (`evals/`): 3 scenarios, 20 trigger queries. With-skill 21/24 vs baseline 19/24 expected checks (single run per arm, n=1; indicative only). The skill adds rule ids, a symmetric-clamp InSAR legend and sourced/synth labels. Gaps found in the evals were fixed with 3 new synth rules: S18 (no-data legend class), D10 (source and date per layer), E09 (AIS match gate).
- Final-review fix wave: corrected rule counts (103) in SKILL.md/README with a packaging test, retyped `severity-5` and `detection-confidence` palettes as qualitative, `--persist -f json` keeps stdout valid JSON (status messages on stderr), accent-folding slugs with problem-id fallback, `--json` with `--blueprint`, match scores in the blueprint, `map` ignored as noise in problem search, clean error for a missing `--data-dir`, Leaflet lf-06 and OpenLayers ol-01 stack fixes, generic README install path.
