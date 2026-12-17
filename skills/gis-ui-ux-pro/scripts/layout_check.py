#!/usr/bin/env python3
"""Measure a running map screen in a real browser and report layout defects.

Checks, per viewport: map controls and attribution covered or off screen
(C01, C02, L11, C04), floating panels overlapping each other (L11), text
smaller than --min-font, text cut off by its box, page-level horizontal
scroll, how much of the viewport the map keeps, and --expect texts (B10).
QA pass: --preset monitor --screenshot DIR --blur --cvd deuteranopia,achromatopsia
saves the blurred (B11) and colour-vision (A07) copies to look at.
--a11y adds: targets under 24x24 px without spacing (A11), Tab order with no
visible focus or a focus trap (A04, A03), and animations still looping under
prefers-reduced-motion (A09). --expect-file checks a fixture of known totals
against widget texts and JS expressions such as rendered feature counts (B10).

Needs Playwright (optional; the rest of the skill is stdlib only):
    python -m pip install playwright && python -m playwright install chromium

Exit codes: 0 no high/medium findings, 1 high/medium findings, 2 bad
arguments, 3 Playwright missing, 4 page failed to load or a --click/--wait-for
selector was not found.
"""
import argparse
import json
import re
import sys
from pathlib import Path

# PROBE, A11Y_JS, FOCUS_JS and MOTION_JS are read as text by other runners (skylia-qa's
# lib/gis-kit.mjs): keep each as `NAME = r"""` + one JS function + `"""` and keep the names.
# ponytail: DOM-only. Labels drawn in the WebGL canvas and overlays with
# pointer-events:none are invisible to these checks; use screenshots for those.
PROBE = r"""
(opts) => {
  const VENDOR = /^(maplibregl|mapboxgl|leaflet|ol|cesium)-/;
  const MAP = '.maplibregl-map,.mapboxgl-map,.leaflet-container,.ol-viewport,.cesium-widget';
  const CTRL = '.maplibregl-ctrl,.mapboxgl-ctrl,.leaflet-control,.ol-control,.cesium-viewer-toolbar';
  const ATTR = '.maplibregl-ctrl-attrib,.mapboxgl-ctrl-attrib,.leaflet-control-attribution,.ol-attribution,.cesium-widget-credits';
  const W = innerWidth, H = innerHeight;
  const vis = el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0;
  };
  const inView = r => r.right > 0 && r.bottom > 0 && r.left < W && r.top < H;
  const name = el => el.id ? '#' + el.id : el.tagName.toLowerCase() +
    (typeof el.className === 'string' && el.className.trim()
      ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  const path = el => { const p = []; for (let e = el; e && e !== document.body && p.length < 3; e = e.parentElement) p.unshift(name(e)); return p.join(' > '); };
  const vendor = el => { for (let e = el; e; e = e.parentElement) if ([...e.classList].some(c => VENDOR.test(c))) return true; return false; };
  const out = { viewport: [W, H], map: null, findings: [] };
  // The same message on many elements (a badge repeated in a list) is one finding with a count.
  const add = (rule, severity, message, el) => {
    const f = out.findings.find(x => x.rule === rule && x.message === message);
    if (f) f.count++;
    else out.findings.push({ rule, severity, message, element: el ? path(el) : '', count: 1 });
  };

  const map = [...document.querySelectorAll(MAP)].find(vis);
  if (map) {
    const r = map.getBoundingClientRect();
    out.map = { width: Math.round(r.width), height: Math.round(r.height), share: Math.round(100 * r.width * r.height / (W * H)) };
  } else add('-', 'info', 'No map container found (MapLibre, Mapbox, Leaflet, OpenLayers, Cesium)');

  // Topmost element at a few points of el; null when el itself is on top.
  const coveredBy = el => {
    const r = el.getBoundingClientRect();
    for (const fx of [0.5, 0.15, 0.85]) {
      const x = r.left + r.width * fx, y = r.top + r.height / 2;
      if (x < 0 || y < 0 || x >= W || y >= H) return 'off screen';
      const top = document.elementFromPoint(x, y);
      if (top && !el.contains(top) && !top.contains(el)) return top;
    }
    return null;
  };
  // Off screen because the page or a panel scrolls (a map below the fold on a phone) is reached by
  // scrolling, not lost: only info. Off screen with nothing to scroll to it is the defect: a fixed element
  // never moves, and each axis it is off on needs a scroller that can scroll that way and whose content holds it
  // (left:-9999px sits before the scroll origin, so vertical scrolling never gets there).
  // ponytail: does not check that the scroller itself is on screen.
  const scrollReach = el => {
    const r = el.getBoundingClientRect();
    for (let e = el; e && e !== document.documentElement; e = e.parentElement) if (getComputedStyle(e).position === 'fixed') return false;
    const reach = x => {
      const can = (ov, size, view) => /(auto|scroll)/.test(ov) && size > view + 1;
      const at = (box, scroll) => x ? r.left - box.left + scroll : r.top - box.top + scroll, len = x ? r.width : r.height;
      for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
        const s = getComputedStyle(e), total = x ? e.scrollWidth : e.scrollHeight;
        if (!can(x ? s.overflowX : s.overflowY, total, x ? e.clientWidth : e.clientHeight)) continue;
        const p = at(e.getBoundingClientRect(), x ? e.scrollLeft : e.scrollTop);
        if (p >= 0 && p + len <= total + 1) return true;
      }
      const d = document.scrollingElement || document.documentElement;
      const locked = [document.documentElement, document.body].some(e => /(hidden|clip)/.test(x ? getComputedStyle(e).overflowX : getComputedStyle(e).overflowY));
      const p = at({ left: 0, top: 0 }, x ? scrollX : scrollY);
      return !locked && p >= 0 && p + len <= (x ? d.scrollWidth : d.scrollHeight) + 1;
    };
    return (!(r.left < 0 || r.right > W) || reach(true)) && (!(r.top < 0 || r.bottom > H) || reach(false));
  };
  if (map) {
    const attr = [...document.querySelectorAll(ATTR)].filter(vis);
    if (!attr.length) add('C01', 'high', 'No visible attribution control on the map', map);
    for (const a of attr) {
      const c = coveredBy(a);
      if (c === 'off screen' && scrollReach(a)) add('C01', 'info', 'Attribution is below the fold (reached by scrolling)', a);
      else if (c) add('C01', 'high', c === 'off screen' ? 'Attribution is off screen' : 'Attribution is covered by ' + path(c), a);
    }
    if (map.matches('.mapboxgl-map') && ![...document.querySelectorAll('.mapboxgl-ctrl-logo')].some(vis))
      add('C02', 'high', 'Mapbox logo is not visible', map);
    for (const c of [...document.querySelectorAll(CTRL)].filter(vis)) {
      if (c.matches(ATTR) || c.querySelector(ATTR)) continue;
      const by = coveredBy(c);
      if (by === 'off screen' && scrollReach(c)) continue;
      if (by) add(by === 'off screen' ? 'C04' : 'L11', 'high',
        by === 'off screen' ? 'Map control is off screen' : 'Map control is covered by ' + path(by), c);
    }
  }

  // Outermost app-owned floating panels (absolute/fixed, at least 48x48, not map internals).
  // Smaller boxes are a component's own parts (slider thumbs, badges), stacked on purpose.
  const floats = [...document.body.querySelectorAll('*')].filter(el => {
    const p = getComputedStyle(el).position;
    if (p !== 'absolute' && p !== 'fixed') return false;
    const r = el.getBoundingClientRect();
    return r.width >= 48 && r.height >= 48 && inView(r) && vis(el) && !vendor(el);
  }).filter((el, _, all) => !all.some(o => o !== el && o.contains(el)));
  for (let i = 0; i < floats.length; i++) for (let j = i + 1; j < floats.length; j++) {
    const a = floats[i].getBoundingClientRect(), b = floats[j].getBoundingClientRect();
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (w > 2 && h > 2) add('L11', 'medium',
      `Overlaps ${path(floats[j])} by ${Math.round(w)}x${Math.round(h)} px (fine only if intended, e.g. a menu)`, floats[i]);
  }

  // Text size and clipping, one finding per element.
  // Screen-reader-only text (sr-only: 1px box, clip or clip-path) is meant to be invisible: neither small nor cut off.
  // A 1px box hides text only when it is the text's own element or clips what is inside it (overflow not visible);
  // display:contents and zero-size anchors have a 0x0 rect but clip nothing.
  const srOnly = el => { for (let e = el; e && e !== document.body; e = e.parentElement) {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    const tiny = r.width <= 1 || r.height <= 1;
    if ((tiny && (e === el || s.overflowX !== 'visible' || s.overflowY !== 'visible')) ||
        /rect\(0(px)?,?\s*0(px)?,?\s*0/.test(s.clip) || s.clipPath === 'inset(50%)') return true; } return false; };
  const small = new Map(), clipped = new Set();
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const el = n.parentElement;
    if (!el || !n.textContent.trim() || !vis(el) || !inView(el.getBoundingClientRect()) || srOnly(el)) continue;
    const s = getComputedStyle(el), fs = parseFloat(s.fontSize);
    if (fs < opts.minFont && !small.has(el) && !vendor(el)) small.set(el, fs); // the library's scale bar etc. are its own
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      const o = getComputedStyle(e);
      if (o.overflowX !== 'visible' && o.whiteSpace === 'nowrap' && e.scrollWidth > e.clientWidth + 1) { clipped.add(e); break; }
    }
  }
  for (const [el, fs] of small) add('type', 'medium', `Text is ${fs}px, below ${opts.minFont}px: "${el.textContent.trim().slice(0, 40)}"`, el);
  for (const el of clipped) add('D10', 'low', `Text is cut off: "${el.textContent.trim().slice(0, 40)}"`, el);
  if (document.documentElement.scrollWidth > W + 1)
    add('L09', 'medium', `Page scrolls sideways: content is ${document.documentElement.scrollWidth}px wide`, null);
  return out;
}
"""

SEVERITY = ["high", "medium", "low", "info"]
# monitor: an ultrawide wall or desk, a laptop and a phone (B14 and the QA pass in SKILL.md)
PRESETS = {"monitor": "3440x1440,1440x900,375x812"}
CVD = ("protanopia", "deuteranopia", "tritanopia", "achromatopsia")
BLUR_CSS = "html{filter:blur(6px)!important}"

EXPECT_JS = r"""
([sel, want]) => {
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const els = [...document.querySelectorAll(sel)];
  if (!els.length) return 'missing';
  return els.some(e => norm(e.textContent).includes(norm(want))) ? 'ok' : els.map(e => norm(e.textContent)).join(' | ').slice(0, 120);
}
"""


# Interactive elements outside the map library's own chrome; vendor controls are the library's choice.
A11Y_JS = r"""
() => {
  const VENDOR = /^(maplibregl|mapboxgl|leaflet|ol|cesium)-/;
  const vendor = el => { for (let e = el; e; e = e.parentElement) if ([...e.classList].some(c => VENDOR.test(c))) return true; return false; };
  const name = el => el.id ? '#' + el.id : el.tagName.toLowerCase() +
    (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  const W = innerWidth, H = innerHeight;
  const sel = 'button,a[href],input:not([type=hidden]),select,textarea,summary,[role=button],[role=slider],[role=tab],[role=switch],[tabindex]:not([tabindex="-1"])';
  // A visually hidden control (1-2 px, clipped, or transparent) is not the target: its visible label or wrapper is.
  const all = [...document.querySelectorAll(sel)].filter(el => {
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    const hidden = r.width <= 2 || r.height <= 2 || /rect\(0(px)?,?\s*0/.test(s.clip) || s.clipPath === 'inset(50%)' || +s.opacity === 0;
    return !hidden && s.visibility !== 'hidden' && s.display !== 'none' && r.right > 0 && r.bottom > 0 && r.left < W && r.top < H;
  });
  // Inline links inside running text are exempt (WCAG 2.5.8).
  const inline = el => el.tagName === 'A' && getComputedStyle(el).display === 'inline' && el.parentElement &&
    [...el.parentElement.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const boxes = all.map(el => ({ el, r: el.getBoundingClientRect() }));
  const small = [];
  for (const b of boxes) {
    if (vendor(b.el) || inline(b.el) || (b.r.width >= 24 && b.r.height >= 24)) continue;
    const cx = b.r.left + b.r.width / 2, cy = b.r.top + b.r.height / 2;
    // Spacing exception: a 24 px circle on the target's centre touches no other target.
    const crowded = boxes.some(o => {
      if (o === b || o.el.contains(b.el) || b.el.contains(o.el)) return false;
      const dx = Math.max(o.r.left - cx, 0, cx - o.r.right), dy = Math.max(o.r.top - cy, 0, cy - o.r.bottom);
      return Math.hypot(dx, dy) < 12;
    });
    if (crowded) small.push(name(b.el) + ' ' + Math.round(b.r.width) + 'x' + Math.round(b.r.height));
  }
  const mobile = W <= 480 ? boxes.filter(b => !vendor(b.el) && !inline(b.el) && (b.r.width < 44 || b.r.height < 44)).map(b => name(b.el)) : [];
  return { small, mobile };
}
"""

FOCUS_JS = r"""
(mode) => {
  const VENDOR = /^(maplibregl|mapboxgl|leaflet|ol|cesium)-/;
  const vendor = el => { for (let e = el; e; e = e.parentElement) if ([...e.classList].some(c => VENDOR.test(c))) return true; return false; };
  const name = el => el.id ? '#' + el.id : el.tagName.toLowerCase() +
    (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '');
  const look = el => { const s = getComputedStyle(el);
    const ring = s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0 ? s.outlineStyle + s.outlineWidth + s.outlineColor : 'none';
    return [ring, s.boxShadow, s.borderColor, s.backgroundColor, s.color, s.textDecorationLine].join('|'); };
  if (mode === 'init') {
    window.__gisLook = new WeakMap();
    window.__gisKey = new WeakMap(); window.__gisN = 0;
    document.activeElement && document.activeElement.blur && document.activeElement.blur();
    for (const el of document.querySelectorAll('*')) window.__gisLook.set(el, look(el));
    return null;
  }
  // document.activeElement stays the host of a shadow root (or the iframe) while Tab moves through the controls inside it.
  const deep = () => {
    let e = document.activeElement;
    while (e) {
      const n = e.shadowRoot ? e.shadowRoot.activeElement : e.contentDocument && e.contentDocument.activeElement;
      if (!n || n === n.ownerDocument.body || n === n.ownerDocument.documentElement) return e;
      e = n;
    }
    return null;
  };
  const el = deep();
  if (!el || el === document.body || el === document.documentElement) return { name: null };
  const before = window.__gisLook.get(el);
  // key tells elements apart that share a name (tab links with the same classes); name is for the report
  if (!window.__gisKey.has(el)) window.__gisKey.set(el, ++window.__gisN);
  return { name: name(el), key: window.__gisKey.get(el), vendor: vendor(el), visible: before === undefined || before !== look(el) };
}
"""

MOTION_JS = r"""
() => document.getAnimations()
  .filter(a => a.playState === 'running' && a.effect && a.effect.getComputedTiming().iterations === Infinity)
  .map(a => { const t = a.effect.target; return t ? (t.id ? '#' + t.id : t.tagName.toLowerCase() + (typeof t.className === 'string' && t.className ? '.' + t.className.split(/\s+/)[0] : '')) : 'animation'; })
"""

NUMBER_RE = re.compile(r"-?\d[\d,   ]*(?:\.\d+)?|-?\.\d+")


def numbers_in(text):
    """Numbers in a widget text, with thousands separators (comma, space, narrow no-break space) removed."""
    out = []
    for m in NUMBER_RE.finditer(str(text)):
        raw = re.sub(r"[,   ]", "", m.group()).strip()
        try:
            out.append(float(raw))
        except ValueError:
            pass
    return out


def value_matches(want, got):
    """True when got shows want. A number is the first number of the widget text ('1,234 open' shows 1234;
    '12 open · 3 overdue' does not show 3). Text is matched as a whole phrase ('3 requests' is not in '13 requests')."""
    if isinstance(want, bool) or isinstance(got, bool):
        return str(want).lower() == str(got).lower()
    if isinstance(want, (int, float)) or re.fullmatch(r"\s*-?[\d,.   ]+\s*", str(want)):
        target = numbers_in(want) if not isinstance(want, (int, float)) else [float(want)]
        shown = numbers_in(got)[:1]
        return bool(target and shown) and abs(shown[0] - target[0]) < 1e-9
    norm = lambda s: re.sub(r"\s+", " ", str(s)).strip()  # noqa: E731
    return re.search(r"(?<![\w.,])" + re.escape(norm(want)) + r"(?!\w)", norm(got)) is not None


def load_expect_file(path):
    """Fixture of known totals (B10):
    {"text": {"#kpi-open": 3, ".list-count": "3 requests"},
     "js": [{"label": "features drawn", "expr": "map.queryRenderedFeatures({layers: ['req']}).length", "equals": 3}]}
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise argparse.ArgumentTypeError(f"cannot read expect file {path}: {e}")
    if not isinstance(data, dict) or not set(data) <= {"text", "js"}:
        raise argparse.ArgumentTypeError("expect file must be an object with 'text' and/or 'js'")
    text = data.get("text", {})
    js = data.get("js", [])
    if not isinstance(text, dict) or not isinstance(js, list) or \
            any(not isinstance(c, dict) or "expr" not in c or "equals" not in c for c in js):
        raise argparse.ArgumentTypeError("'text' maps selectors to values; 'js' is a list of {label, expr, equals}")
    return {"text": text, "js": js}


def check_expect_file(page, fixture):
    found = []
    for sel, want in fixture["text"].items():
        texts = page.eval_on_selector_all(sel, "els => els.map(e => e.textContent)")
        if not texts:
            found.append({"severity": "high", "rule": "B10", "message": f"Expected widget not found (want {want!r})", "element": sel, "count": 1})
        elif not any(value_matches(want, t) for t in texts):
            shown = " | ".join(re.sub(r"\s+", " ", t).strip() for t in texts)[:120]
            found.append({"severity": "high", "rule": "B10", "message": f"Shows {shown!r}, known total is {want!r}", "element": sel, "count": 1})
    for c in fixture["js"]:
        label = c.get("label") or c["expr"][:60]
        try:
            got = page.evaluate("(expr) => { const v = (0, eval)(expr); return v === undefined ? null : v; }", c["expr"])
        except Exception as e:  # noqa: BLE001 - a page error is a finding, not a crash
            found.append({"severity": "high", "rule": "B10", "message": f"{label}: could not evaluate ({str(e).splitlines()[0][:80]})", "element": "", "count": 1})
            continue
        if not value_matches(c["equals"], got):
            found.append({"severity": "high", "rule": "B10", "message": f"{label}: got {got!r}, known total is {c['equals']!r}", "element": "", "count": 1})
    return found


def check_a11y(page, max_tabs=60):
    found = []
    t = page.evaluate(A11Y_JS)
    if t["small"]:
        found.append({"severity": "medium", "rule": "A11", "element": t["small"][0], "count": len(t["small"]),
                      "message": "Target under 24x24 px with no spacing around it: " + ", ".join(t["small"][:4])})
    if t["mobile"]:
        found.append({"severity": "low", "rule": "A11", "element": t["mobile"][0], "count": len(t["mobile"]),
                      "message": "Target under 44 px on a phone-width screen: " + ", ".join(t["mobile"][:4])})
    page.evaluate(FOCUS_JS, "init")
    seen, last, repeats, no_ring = [], None, 0, []
    for _ in range(max_tabs):
        page.keyboard.press("Tab")
        r = page.evaluate(FOCUS_JS, "step")
        if r["name"] is None:
            if seen:
                break  # focus left the page: the cycle is complete
            continue
        if r["key"] == last:
            repeats += 1
            if repeats >= 2:
                found.append({"severity": "high", "rule": "A03", "element": r["name"], "count": 1,
                              "message": "Keyboard focus is stuck: Tab does not move past this element"})
                break
            continue
        repeats, last = 0, r["key"]
        if seen and r["key"] == seen[0]:
            break
        seen.append(r["key"])
        if not r["visible"] and not r["vendor"]:
            no_ring.append(r["name"])
    if no_ring:
        found.append({"severity": "medium", "rule": "A04", "element": no_ring[0], "count": len(no_ring),
                      "message": "No visible focus when reached with Tab: " + ", ".join(no_ring[:4])})
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_timeout(300)
    loops = page.evaluate(MOTION_JS)
    page.emulate_media(reduced_motion="no-preference")
    if loops:
        found.append({"severity": "medium", "rule": "A09", "element": loops[0], "count": len(loops),
                      "message": "Animation keeps looping under prefers-reduced-motion: reduce: " + ", ".join(sorted(set(loops))[:4])})
    return found


def parse_size(s):
    try:
        w, h = (int(v) for v in s.lower().split("x"))
        return w, h
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must be WIDTHxHEIGHT, got {s!r}")


def parse_sizes(s):
    return [parse_size(v) for v in s.split(",")]


def parse_expect(s):
    """'SELECTOR=TEXT' -> (selector, text); the '=' that splits is the first one after the selector's last ']'."""
    i = s.find("=", s.rfind("]") + 1)
    if i <= 0 or not s[:i].strip():
        raise argparse.ArgumentTypeError(f"expect must be SELECTOR=TEXT, got {s!r}")
    return s[:i].strip(), s[i + 1:]


def parse_cvd(s):
    out = [v.strip() for v in s.split(",") if v.strip()]
    bad = [v for v in out if v not in CVD]
    if bad or not out:
        raise argparse.ArgumentTypeError(f"unknown vision deficiency {', '.join(bad) or s!r}; use {', '.join(CVD)}")
    return out


def check_expect(page, expects):
    found = []
    for sel, want in expects:
        got = page.evaluate(EXPECT_JS, [sel, want])
        if got == "ok":
            continue
        msg = "Expected element not found" if got == "missing" else f"Expected text {want!r} missing (shows {got!r})"
        found.append({"severity": "high", "rule": "B10", "message": msg, "element": sel, "count": 1})
    return found


def extra_shots(page, base, blur, cvd):
    """Blurred copy (salience test, B11) and colour-vision copies (A07) of the current view."""
    out = []
    if blur:
        tag = page.add_style_tag(content=BLUR_CSS)
        out.append(f"{base}-blur.png")
        page.screenshot(path=out[-1])
        tag.evaluate("e => e.remove()")
    if cvd:
        cdp = page.context.new_cdp_session(page)
        for t in cvd:
            cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": t})
            out.append(f"{base}-{t}.png")
            page.screenshot(path=out[-1])
        cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": "none"})
    return out


def check(url, sizes, clicks, wait, wait_for, min_font, shots, settle, expects=(), blur=False, cvd=(),
          a11y=False, expect_file=None):
    from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

    def calm(page):
        # Maps keep loading tiles and data after "load"; measuring early catches half-placed labels.
        if settle:
            try:
                page.wait_for_load_state("networkidle", timeout=settle)
            except PlaywrightTimeout:
                pass  # a live feed never goes idle: measure anyway after --wait
        page.wait_for_timeout(wait)

    reports = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for w, h in sizes:
            page = browser.new_page(viewport={"width": w, "height": h})
            page.goto(url, wait_until="load")
            if wait_for:
                page.wait_for_selector(wait_for)
            calm(page)
            for sel in clicks:
                page.click(sel)
                calm(page)
            rep = page.evaluate(PROBE, {"minFont": min_font})
            rep["findings"] += check_expect(page, expects)
            if expect_file:
                rep["findings"] += check_expect_file(page, expect_file)
            if shots:  # before --a11y: the Tab walk scrolls panels and the page and leaves a focus ring
                Path(shots).mkdir(parents=True, exist_ok=True)
                rep["screenshot"] = str(Path(shots) / f"layout-{w}x{h}.png")
                page.screenshot(path=rep["screenshot"])
                more = extra_shots(page, rep["screenshot"][:-4], blur, cvd)
                if more:
                    rep["extra_screenshots"] = more
            if a11y:
                rep["findings"] += check_a11y(page)
            rep["findings"].sort(key=lambda f: SEVERITY.index(f["severity"]))
            reports.append(rep)
            page.close()
        browser.close()
    return reports


def render(reports):
    lines = []
    for rep in reports:
        w, h = rep["viewport"]
        m = rep["map"]
        head = f"{w}x{h}  " + (f"map {m['width']}x{m['height']} ({m['share']}% of viewport)" if m else "no map")
        lines.append(head)
        for f in rep["findings"]:
            n = f" (x{f['count']})" if f["count"] > 1 else ""
            lines.append(f"  {f['severity']:<6} {f['rule']:<5} {f['message']}{n}" + (f"  [{f['element']}]" if f["element"] else ""))
        if not rep["findings"]:
            lines.append("  no findings")
        if rep.get("screenshot"):
            lines.append(f"  screenshot: {rep['screenshot']}")
        for p in rep.get("extra_screenshots") or []:
            lines.append(f"  screenshot: {p}")
    return "\n".join(lines)


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Measure a map screen in a browser and report layout defects.")
    ap.add_argument("url", help="Page URL (http://, https:// or file://)")
    ap.add_argument("--sizes", default="1280x800,1440x900,1920x1080",
                    type=parse_sizes, help="Comma-separated WIDTHxHEIGHT list")
    ap.add_argument("--preset", choices=sorted(PRESETS),
                    help="Named size list instead of --sizes; monitor = " + PRESETS["monitor"])
    ap.add_argument("--expect", action="append", default=[], type=parse_expect, metavar="SELECTOR=TEXT",
                    help="Fail (B10) unless an element matching SELECTOR contains TEXT; repeatable, e.g. '#kpi-open=3'")
    ap.add_argument("--expect-file", type=load_expect_file, metavar="JSON",
                    help="Known totals (B10): {\"text\": {SELECTOR: VALUE}, \"js\": [{\"label\", \"expr\", \"equals\"}]}; numbers compare numerically")
    ap.add_argument("--a11y", action="store_true",
                    help="Also check target size (A11), Tab focus visibility and traps (A04, A03) and looping animation under reduced motion (A09)")
    ap.add_argument("--blur", action="store_true", help="With --screenshot: also save a blurred copy for the salience test (B11)")
    ap.add_argument("--cvd", type=parse_cvd, default=[], metavar="TYPES",
                    help="With --screenshot: also save copies under colour-vision emulation, e.g. deuteranopia,achromatopsia")
    ap.add_argument("--click", action="append", default=[], metavar="SELECTOR",
                    help="Click before measuring, e.g. to open a panel or chat (repeatable, in order)")
    ap.add_argument("--wait", type=int, default=1500, help="Extra milliseconds to wait after the page settles and after each click")
    ap.add_argument("--settle", type=int, default=15000,
                    help="Wait up to this many ms for the network to go idle before measuring (0 skips)")
    ap.add_argument("--wait-for", metavar="SELECTOR", help="Wait until this selector exists before measuring")
    ap.add_argument("--min-font", type=float, default=12, help="Smallest acceptable text size in px (default 12)")
    ap.add_argument("--screenshot", metavar="DIR", help="Save one screenshot per size into DIR")
    ap.add_argument("--json", action="store_true", help="Machine-readable output")
    args = ap.parse_args(argv)
    if args.preset:
        args.sizes = parse_sizes(PRESETS[args.preset])
    if (args.blur or args.cvd) and not args.screenshot:
        ap.error("--blur and --cvd need --screenshot DIR")
    return args


def main(argv=None):
    args = parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    try:
        from playwright.sync_api import Error as PlaywrightError
    except ImportError as e:  # missing, or installed without a dependency such as greenlet
        print(f"Playwright is not installed or incomplete ({e}). Run:\n  python -m pip install --upgrade playwright\n"
              "  python -m playwright install chromium", file=sys.stderr)
        return 3
    try:
        reports = check(args.url, args.sizes, args.click, args.wait, args.wait_for, args.min_font, args.screenshot, args.settle,
                        args.expect, args.blur, args.cvd, args.a11y, args.expect_file)
    except PlaywrightError as e:
        print(f"Could not load or measure the page: {str(e).splitlines()[0]}", file=sys.stderr)
        return 4
    print(json.dumps(reports, indent=2) if args.json else render(reports))
    bad = any(f["severity"] in ("high", "medium") for r in reports for f in r["findings"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
