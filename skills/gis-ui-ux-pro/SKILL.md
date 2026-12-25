---
name: gis-ui-ux-pro
description: GIS and remote-sensing UI/UX design intelligence for map screens - map layouts, layer panels, legends, color ramps, time sliders and before/after compare, EO imagery display, map accessibility and attribution, per-problem dashboard blueprints (vessel detection, flood, InSAR, deforestation, wildfire, fleet tracking, city service requests, parcel registry, data catalogs and more) and distinct-but-familiar signature directions for the map side (basemap tone, panels, motion, hero element) at subtle, balanced or bold intensity. Use when designing, building or reviewing the UI of web maps, GIS dashboards, WebGIS or Earth-observation apps (mapbox-gl, MapLibre, Leaflet, OpenLayers, deck.gl, Cesium, OGC WMS/WFS clients), choosing symbology and palettes for map data, or giving a map product its own visual direction. Not for calling GIS or EO platform APIs, data processing, tiling pipelines, logos or brand identity, or generic non-map UI styling.
---

# GIS UI/UX Pro

Work like a UI/UX designer for map products: ask what matters, ground every choice in the knowledge base, offer distinct directions with a safe fallback, and critique your own work before delivering. The knowledge base holds 162 rules, 34 smells, 31 problem playbooks (each with a dashboard contract), 6 base tab types, 33 palettes, 37 widgets, 10 layouts, 12 signature directions and 6 stack guides. The search script is the entry point; the two reference files are generated from the same data.

## When to apply

Apply when the work touches the **map surface or what sits around it**:

- Designing a new GIS dashboard, WebGIS app or EO viewer ("design a flood dashboard", "311 requests map for residents").
- Choosing symbology: color ramps, class breaks, legends, no-data and uncertainty encoding.
- Layer panels, basemaps, time sliders, swipe/compare, AOI drawing, popups, alert lists linked to the map.
- Giving a map product its own look ("make it feel less generic", "a signature for our fleet screen").
- Reviewing or auditing an existing map screen (code or screenshot).
- Library-specific map UI in mapbox-gl / MapLibre, Leaflet, OpenLayers, deck.gl, Cesium, or OGC service clients.

**Hand off** generic styling (fonts outside the map, brand system, buttons, forms, general page accessibility) to `ui-ux-pro-max` or `impeccable` if installed. Use both when a screen needs both.

**With ui-ux-pro-max:** it owns the app shell (type scale, buttons, forms, brand colours); this skill owns the map region and the panels that explain it, and wins on conflict there: no glass or blur over the map (A14), brand colours never encode data (S19), map motion follows the direction's motion recipe and reduced motion (A13). Map its dials to intensity: subtle ≈ `--variance 1-3 --motion 1-3`, balanced ≈ `4-7`, bold ≈ `8-10`; use `--density 8+` for ops screens.

**Do not apply** to operating a GIS/EO platform through its API, backend processing, tiling pipelines, or logo/brand identity work.

## Rule priority

When rules compete or time is short, satisfy categories in this order. Every `critical` rule sits in categories 1-3.

| # | Category (`category` in rules.csv) | Covers | Rule ids |
|---|---|---|---|
| 1 | `accessibility` - Accessibility & legibility | Text alternative, keyboard, no color-only meaning, contrast, focus, reduced motion | A.. |
| 2 | `controls` - Map chrome & attribution | Attribution, logo, control corners, scale bar, search/coordinate entry, basemap switcher | C.. |
| 3 | `symbology` - Symbology & legend | Normalized choropleths, classes, CVD-safe ramps, clustering, legends | S.. |
| 4 | `layers` - Layers | Purposeful layers, visible scale range, layer order, opacity, grouping | Y.. |
| 5 | `interaction` - Interaction | Hover vs click, popups, linked brushing, active filters, safe popup HTML, PII | I.. |
| 6 | `temporal` - Temporal | Compare modes, A/B date labels, time slider, UTC date filters | T.. |
| 7 | `eo` - EO specifics | Composite naming, fixed index ranges, SAR in dB, scene cards, detection confidence | E.. |
| 8 | `widgets` - Widgets | KPIs, freshness, uncertainty, alert lists, status workflows | D.. |
| 9 | `dashboard` - Dashboard (glance, trust, flow) | One primary question per screen, precision, readable time axes, one unit, numbers that reconcile and are checked per widget, measured vs forecast, honest deltas, salience, one headline and wordless panels, one screen, one word per concept, back keeps place, review before publish, one question per tab, context carried and shown across tabs | B.. |
| 10 | `charts` - Charts | One question per chart, chart type by relationship, zero-based bars, few parts and lines, gaps for missing data, coverage beside detections, low confidence flagged, modelled vs measured | G.. |
| 11 | `layout` - Layout | Map-first vs data-first, shell and action bar, mobile bottom sheet, z-order | L.. |
| 12 | `performance` - Performance | Vector tiles, slim GeoJSON, clustering, loading and error states | P.. |

Full rule list: [references/quick-reference.md](references/quick-reference.md). Audit checklist, ending with the smell table (smell, fix, rule ids): [references/checklist.md](references/checklist.md).

## Running the script

Python 3 standard library only (except the optional `layout_check.py`, which needs Playwright). Use `python`; if that fails, `python3`, then `py -3` (Windows). A machine can have several Pythons: run `layout_check.py` with the one where `-c "import playwright.sync_api"` succeeds. Always quote the script path.

```bash
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "flood extent sentinel-1" --blueprint
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "citizen service requests by ward" --blueprint --intensity subtle
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "time slider" -d rule
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "tracking replay scrubber" -d direction -n 2
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "attribution control" -s leaflet -n 2
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "heatmap darkest on safe ground" -d smell -n 1
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "who is affected" -d tab -n 1
```

| Flag | Meaning |
|---|---|
| `-d rule\|problem\|palette\|widget\|layout\|direction\|smell\|chart\|tab` | Search one domain (`smell`: a visible anti-pattern, its fix and rule ids; `chart`: which chart answers a question, with its limits; `tab`: a base dashboard tab, the data it needs and what it does with the picked object). Omit to auto-detect (falls back to `rule`). |
| `-s mapbox-maplibre\|leaflet\|openlayers\|deckgl\|cesium\|ogc` | Search one library's or service's stack guide instead of a domain. |
| `-n 1..20` | Number of results (default 3). |
| `--full` | Show full values (default output truncates long fields). |
| `--json` | Machine-readable output. |
| `--blueprint` | Match a problem description to a playbook and expand it into a dashboard blueprint, ending with a Signature section and the checklist. |
| `--intensity subtle\|balanced\|bold` | Blueprint only: override the problem's default intensity. |
| `--direction <id>` | Blueprint only: force a direction as primary. Unknown id exits 2 and lists the ids. |
| `-f markdown\|json` | Blueprint format (JSON includes a `signature` object). |
| `--persist -o DIR -p NAME` | Write `gis-design/<slug>/BLUEPRINT.md` under `DIR`. Refuses to overwrite unless `--force`. |

Exit codes: `0` for results and for "No matches" (which lists suggested keywords); `1` when `--blueprint` matches no problem (it prints the problem ids); `2` for argument errors, including `--intensity`/`--direction` without `--blueprint`.

### Evidence labels

Rules, problems, palettes and directions carry `evidence`:

- `sourced` - taken from the cited `source_url` (official docs, standards, published guidance). State it as established guidance and cite the URL when it matters.
- `synth` - synthesized guidance: a reasoned default, not a single-source fact. Present it as a recommended default, say so, and let the user override it.

Never present `synth` content as sourced, and never invent hex values when a palette exists in the data.

## Signature: distinct but familiar

Users trust maps that work like the maps they know (Jakob's law) and judge polished screens as easier to use (aesthetic-usability effect). So be most advanced yet acceptable: vary the look, never the conventions.

| Layer | What it holds | Rule |
|---|---|---|
| **Locked conventions** | Control positions, standard interactions and icons, CVD-safe data ramps from `palettes.csv`, attribution | Never varied |
| **Signature zones** | Basemap tone/recipe, panel shape and material, type pair, one accent, motion, marker/cluster grammar, exactly one hero element | Varied per product |
| **Intensity** | How far the signature zones move | Suggested by the problem, user overrides |

| Intensity | Audience | Feels like |
|---|---|---|
| `subtle` | Public and civic (residents, citizens, open data) | Quiet basemap, solid panels, near-instant motion, the hero element does the talking |
| `balanced` | Ops and analyst tools (control rooms, field, EO analysts) | Purposeful tone (dark ops, terrain, imagery-first), compact panels, one live accent |
| `bold` | Pre-sales, story, events, wall displays | Tilt, glow, editorial type, choreographed motion, still with a 2D and reduced-motion path |

**Hard rule (S19):** the signature never recolours data and never moves standard controls. Accents never reuse a data-ramp hue. Removing the signature must leave a fully usable app.

Map-specific constraints the directions already respect: the basemap recedes; dark basemaps are designed, not inverted, so no black halos on black (S20); text 4.5:1 and graphics 3:1 on the chosen basemap; `prefers-reduced-motion` means jumpTo instead of flyTo, crossfades, no looping animation, and a pause control for continuous motion (A13); glass/blur only over imagery-free areas with a reduce-transparency option (A14); 3D always ships with a 2D toggle; a command bar adds to, never replaces, a visible search box (I16).

## Workflow: design a new screen with a signature

**1. Real data, then discovery.** If the product has results, start there: run `python "${CLAUDE_SKILL_DIR}/scripts/data_profile.py" <table.csv|table.json>` on each result table. It shows what each column holds, the gaps, and which questions the data can answer. A tile the data cannot support is not designed.

Then ask at most 3 questions, only for what the user's message and the project (README, `package.json`, existing styles) leave open:

- Who uses it and where? (public web, office desk, field tablet, wall display)
- What feeling should it leave? (calm and trustworthy, fast and alert, impressive)
- Any brand constraints? (colors, fonts, an existing design system)

If the user wants speed, skip the questions and state your assumptions in the summary.

**2. Blueprint.** Run `--blueprint` with a one-line description in the user's words (sensor + target + purpose + audience). Check the matched problem and the runner-up; if the runner-up fits better, re-run with its terms. Add `--intensity` when discovery contradicts the problem's default (a public flood map is `subtle`; a pitch demo of the same data is `bold`). For 3D, pre-sales or story pitches pass `--intensity bold` and a fitting `--direction` (e.g. `urban-twin`, `newsroom-story`), since no playbook defaults to bold. The blueprint opens with the **Dashboard contract** (synth default): the one question the screen answers at a glance, the answer shape, what builds trust (units, time, source, measured vs forecast) and the flow (drill-down, back, review). Present it first and adapt it to the user's audience (B01-B19). Make it concrete before any UI: the 3-6 numbers that answer the question, each problem as a numeric rule ("score >= 6 inside a zone"), the action beside each problem (I17), and a small fixed dataset, cut from the real results when they exist, with its expected answers (B10). Map the monitoring sequence to zoom (Y10): overview (heat or density) at low zoom, zones needing attention at mid zoom, features with their actions up close.

Next comes the **Tab plan** (synth default): the tabs this problem's questions call for, with the chart or map that answers each question (its limits are in the Chart plan). There is no fixed set. Complete it with the contract and show both to the user before any UI:

- Check each Needs against the data profile. Drop a tab whose data will never exist (B19), add one when the data answers a question that is not there, rename to the user's words. One tab left means no tab bar (B16).
- The base types (`-d tab`) are a start. A tab of the problem's own (cells marked "(fill in)") stays only when you can write its question, its data, what it does with the carried area, dates, filters and object, and where it leads. Otherwise it is a section of another tab.
- Say for every tab what happens to the picked object when it opens (B17, B18), also when the object is not there on that date.

The blueprint then gives the layout with ASCII and mobile sketches, layers, palettes, widgets with states, temporal UI, interactions, alerts, pitfalls, then:

- **Screen spec:** a region table (region, position, size, which widgets it holds) for desktop and phone, the map-control corners and legend placement, and five whole-screen states (first load, no results, layer error, stale/offline, feature selected). Widgets marked "(fallback)" had no preferred region in this layout: decide where they go. With several tabs the table describes the first one: write one for every other tab, with the header, filters and map controls in the same place. Hand this table to developers as the screen description.
- **Signature:** intensity with its reason, primary and alternative directions, a safe `subtle` baseline that differs from both directions (a third linked direction, else Civic Paper, else "<Primary> with signature removed (locked conventions, default markers, no hero)"), locked conventions plus the primary direction's must-keeps, a token table for the primary (basemap, surface, motion, marker, type pair, accent), the hero element with one variation per axis, and a test plan (5-second, preference baseline vs primary, first-click, squint). A note appears when fewer than two directions fit the intensity or a forced direction is outside its range.
- **Pre-delivery checklist** with rule ids.

**3. Settle the charts, then fill gaps.** Give the data profile, the tables and the draft tiles to the `gis-chart-editor` agent (see Agents below) and apply its keep, change or drop per tile. Check chart blocks that hold rows with `python "${CLAUDE_SKILL_DIR}/scripts/chart_lint.py" <file>`. Fill the rest with one concern per query: `-d palette` for ramps, `-d widget` for states, `-d rule` for a behavior, `-d direction` for another look. Detect the map library from `package.json` or imports and run `-s <stack>` for what you will implement (attribution, layer order, clustering, picking, credits).

**4. Present two directions plus the safe baseline.** Short and contrasting, not three variants of the same thing. For each: one line of mood, what the user sees first, the hero element, and a small text sketch. Use the direction's `variation_axes` to make it this product's own (density, temperature, radius, tempo, hero variant) so two products never get identical output. Recommend one and say why in one sentence.

```text
A  Civic Paper (subtle)          B  Canvas Studio (subtle)        Baseline: Civic Paper
+--------------------------+     +--------------------------+     with signature removed
| [search]          [+][-] |     | [search] [tools]  [+][-] |     plain light basemap,
|  . .   .  light gray     |     |   soft strokes, sticky   |     solid panels, default
|    .  .   base, dots     |     |   note annotations       |     markers, no hero.
| "Each dot = one report,  |     | [sketch][note][share]    |     Ships if the signature is cut.
|  last 30 days"   [legend]|     |                 [legend] |
+--------------------------+     +--------------------------+
```

**5. Mockup, approved by the user before the build.** A mockup drawn apart from the product promises what the product cannot show.

- If the project has dashboard components, build the mockup from them with real results. A free HTML sketch may help choose a direction, but it is not the mockup to approve.
- Only when no components exist, use `impeccable` if installed (hand it the token table and the locked conventions; this skill reviews the map side), or write one static HTML file: MapLibre GL JS from a CDN, OpenFreeMap as the keyless basemap (`https://tiles.openfreemap.org/styles/positron`, `.../liberty` or `.../bright`), restyled only through the direction's basemap recipe, plus the panels, legend and hero element. Use real results; invent data only when none exist, and then label the mockup "Sample data" on the screen. Keep MapLibre's attribution control visible; it must show "OpenFreeMap © OpenMapTiles Data from OpenStreetMap" with links to openfreemap.org, openmaptiles.org and openstreetmap.org/copyright (the OpenFreeMap part is optional, the OpenMapTiles and OpenStreetMap parts are not).
- Keep a screenshot of the approved mockup for step 7. Write into the user's project only when asked; otherwise use a scratch location and say where.

**6. Self-critique before delivery.** Run the blueprint checklist plus any `critical` items in [references/checklist.md](references/checklist.md) that apply, then these signature checks. Report anything you could not meet.

- [ ] No locked convention changed (control corners, interactions, icons, attribution).
- [ ] Data ramps untouched: palette ids from the data, accent hue not in any ramp.
- [ ] Reduced-motion path specified (jumpTo, crossfade, pause control).
- [ ] Contrast checked on the chosen basemap: text 4.5:1, graphics 3:1, halos visible.
- [ ] Signature removable: the safe baseline still works with the same layout and data.

**7. Pre-delivery QA (once anything renders).** Machine checks block, agents advise, the user approves. Look at every screenshot; reading code is not seeing the screen.

0. Static map checks: `python "${CLAUDE_SKILL_DIR}/scripts/map_lint.py" <src dir or file>` (stdlib, no browser). It flags attribution off or hidden (C01, C02), attributes rendered as HTML (I10), personal fields in popups (I11), rainbow ramps (S08), ramp classes that merge under protan, deutan or tritan vision (S09), label and panel contrast (A06), zone-less date-time strings (T10), removed focus outlines (A04), small controls (A11), camera or looping motion with no reduced-motion path or pause (A13, A09), drag-only handlers (A05) and data-driven layers no legend names (S14, low). Fix or justify each high and medium finding; silence a deliberate one with `// gis-lint: ignore[RULE] reason`.
1. Known totals (B10): each widget (KPI text, features on the map, list rows, chart sum, popup numbers) matches the fixture's expected answers, checked on its own. Put them in a JSON fixture and pass `--expect-file` to `layout_check.py` (`{"text": {"#kpi-open": 3}, "js": [{"label": "features drawn", "expr": "map.queryRenderedFeatures({layers: ['req']}).length", "equals": 3}]}`); numbers compare numerically, so "1,234" matches 1234.
2. Tabs (B17, B18), when there are several: set a filter, pick an object, change tab. `python "${CLAUDE_SKILL_DIR}/scripts/layout_check.py" <url> --click "<filter button>" --click "<list row of an object>" --click "<tab>" --expect "<object chip>=<object name>" --expect "<filter chip>=<filter>"`, once per tab. When the filter is a `<select>` or slider, which `--click` cannot set, open the page with the filter already in the URL instead. Click a list row, since a mark on the map canvas has no selector, and take an object whose name is not part of another name. The script reports a miss as B10: call it B17 when the object or filter is lost, B18 when it still acts but is not shown.
3. Words audit (B12): count the sentences outside tooltips, empty and error states; at most one, the headline, and it must change when a filter changes the result.
4. Salience (B11, S21): on the blurred shot the eye lands first on the answer or the flagged features.
5. Shots: `python "${CLAUDE_SKILL_DIR}/scripts/layout_check.py" <url> --preset monitor --screenshot <dir> --blur --cvd deuteranopia,achromatopsia --expect "<kpi selector>=<expected>"`, then look at the normal, blurred and colour-vision copies at 3440, 1440 and 375 (B14: KPIs and the problem area fit at 1440x900). Add `--a11y` for targets under 24x24 px (A11), Tab stops with no visible focus or a focus trap (A04, A03) and animations still looping under reduced motion (A09). Exit 3 (no Playwright in this Python) or 4 (page not loaded) means it could not run, which is not a pass: try the other Pythons, offer the install command it prints, and report the page as unchecked until it runs.
6. Compare the built page with the approved mockup at the same size, region by region. Fix what got worse, or tell the user why it differs. Run `-d smell` for anything that looks off.
7. When the machine checks have no open high or medium finding, give the page to the `gis-dashboard-reviewer` agent. Fix and repeat with a fresh reviewer until it passes, at most 3 rounds; then show the user the shots, scores and open findings and let them decide. INCOMPLETE means supply the missing input or go to the user, not another fix round. A pass is not approval either.

**Agents.** `gis-chart-editor` and `gis-dashboard-reviewer` come with the plugin, in `agents/` two folders above this skill. In a host without plugin agents, start a fresh session with the file's text as its prompt. Never grade your own page. Give the reviewer only the URL, mockup, data, machine output and round number, not who built the page or how.

Use `--persist` only when the user wants the blueprint saved in their project.

### Output style

Lead with a 5-line summary, then details:

```text
Problem:   service-requests (runner-up data-catalog) - residents reporting city issues
Layout:    map-first with list drawer; bottom sheet on mobile
Direction: Civic Paper, subtle (alt Canvas Studio; baseline Civic Paper with signature removed)
Hero:      sentence legend "Each dot = one report, last 30 days"
Risks:     PII in popups (I11) - status by colour only (A07) - stale data without timestamp (D02)
```

Then: the tab plan when there are several tabs (per tab its question, its data, what the picked object does there and where the tab leads), directions with sketches, the screen spec (regions, sizes, states), layers table (default on/off, symbology, palette hex), widgets with loading/empty/error/stale states, temporal UI, interactions, alert encoding, tokens, pitfalls, checklist. Cite rule ids (`S09`, `A07`). No repeated boilerplate: say each thing once, skip sections the blueprint already makes obvious.

## Workflow: reviewing an existing screen

1. Read the code (map init, layer definitions, legend, controls, popups) or the screenshot.
   Run `python "${CLAUDE_SKILL_DIR}/scripts/map_lint.py" <src>` on the code first; its findings carry rule ids and file:line, and are candidates to confirm, not verdicts. If the app runs locally, measure it too: `python "${CLAUDE_SKILL_DIR}/scripts/layout_check.py" http://localhost:5173/ --click "<selector that opens a panel>" --screenshot <scratch dir>`. It reports, per size (default 1280, 1440, 1920; `--preset monitor` for 3440, 1440, 375), attribution or controls covered or off screen (C01, C02, L11, C04), floating panels overlapping (L11), text below `--min-font` (default 12px), text cut off (D10), sideways page scroll, the map's share of the viewport, and `--expect SELECTOR=TEXT` mismatches (B10); `--blur` and `--cvd` save copies for the salience and colour-vision checks. It needs Playwright; if it exits 3 with every Python, tell the user the install command it prints, continue by reading code and say the layout was not measured. Treat overlaps as candidates: a menu over a panel can be intended. If labels look half-placed on the screenshot, raise `--wait`. It only sees the DOM, so check canvas labels on the screenshot.
2. If the problem type is clear, run `--blueprint` for it so you know the expected layers, pitfalls, checklist and dashboard contract.
3. Before the checklist, write the screen's actual glance question, trust cues and flow, and compare them with the contract. Each difference is a finding citing the rule id the contract item names (B01-B19 for glance, trust and flow). Cite a B rule only when the screen (code or screenshot) visibly shows the defect it names; do not list B rules as pass / n-a or as optional extras. B07 and B08 need visible navigation (a detail that closes, a back action) or feedback UI (a toast/message) on the screen being reviewed; B06 needs a forecast, modelled or estimated value on screen; B16-B19 need a dashboard with tabs.
4. Walk [references/checklist.md](references/checklist.md) group by group. Mark each item pass / fail / not applicable.
5. For each failure, look up the rule with `-d rule` (or `-s <stack>` for the fix in that library) to get do/don't and why.
6. If the user asks about the look, compare against the blueprint's directions and check the signature list above (a recoloured ramp or moved control is a finding, not a style choice).
7. Open with a one-line verdict ("Better, not good yet") and 2-4 things that work, then report findings ordered by severity (critical, high, medium, low). Within one severity, order by harm: honesty (numbers that disagree or mislead: B05, B10, B13, B06) before salience (B11, S21), then hierarchy, words (B12), smells (`-d smell`) and polish. Each finding has: rule id, what you observed (file:line or screen region), why it matters, and the concrete fix.
8. Findings are defects in what the code or screen does. Accessibility (keyboard, text alternative, contrast, colour-only meaning), privacy, attribution and security gaps always stay in the severity-ordered findings, even when the feature is absent. Only optional features it never attempts (search, legend extras, table view) go last in an "Also consider (low, optional)" list, unless the user asked for a full audit.

Review checklist for yourself:

- [ ] Every finding cites a rule id or is labeled as general advice.
- [ ] Critical items (attribution, color-only meaning, keyboard, normalized choropleths) were checked explicitly.
- [ ] `synth` guidance is labeled as a default, not a requirement.

## Query contract

- **One intent per query**, 2-5 meaningful terms: `"legend hidden layers"`, not `"make the map look good and accessible"`.
- **Pass the domain or stack** when you know it; auto-detection is a fallback.
- **Verify the top result** (id, name, domain) actually answers the question before using it.
- **Retry once** with a narrower rewrite or explicit `-d`/`-s` if the output is "No matches" or off-topic. Use the suggested keywords it prints.
- **If the retry fails**, say no match was found and label your advice as general guidance, not from the knowledge base. Do not cycle through unrelated keywords.
- **Do not persist** a blueprint whose matched problem does not fit the user's problem.

Problem ids for `--blueprint` and `-d problem`: object-detection, maritime-awareness, land-change, surface-water-drought, flood, ground-deformation, wildfire, deforestation, oil-spill, crop-health, urban-planning, infrastructure-network, disaster-response, air-quality-heat, fleet-tracking, site-suitability, demographic-choropleth, real-estate, public-health, mining, coastal-erosion, crime-mapping, service-requests, asset-survey, parcel-registry, enforcement-casework, data-catalog, vegetation-cover-admin, hazard-site-screening, weather-monitoring, sar-wind-field.

Direction ids for `--direction` and `-d direction`: civic-paper, field-atlas, night-ops, signal-track, orbital-lightbox, newsroom-story, canvas-studio, analytic-glow, living-atmosphere, conservation-signal, urban-twin, heritage-atlas.

## Worked example

User: "Design a vessel tracking screen for our ops room, using MapLibre. It shouldn't look like every other dark dashboard."

```bash
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "vessel tracking ais ops" --blueprint
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "vessel heading icon trail" -d direction -n 2
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "alert list" -d widget -n 1
python "${CLAUDE_SKILL_DIR}/scripts/search.py" "attribution layer order" -s mapbox-maplibre
```

1. Audience (ops room) and library are known, so discovery asks two questions: the feeling (calm watch vs fast alerting) and any brand colors.
2. The blueprint suggests `balanced`, primary Signal Track (track replay scrubber as hero, type by shape before colour), alternative Night Ops (freshness strip with live/stale pulse), and Civic Paper as the safe baseline.
3. Present A and B with sketches, recommend Signal Track because replay answers the ops room's "what happened here" question; keep data colours from the blueprint's palettes.
4. Self-critique: attribution and logo visible (C01, C02), status not colour-only (A07), stale-data timestamp (D02), reduced-motion path for the scrubber playback, contrast of labels on the dark basemap, baseline still works.
