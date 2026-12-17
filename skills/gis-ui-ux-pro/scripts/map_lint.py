#!/usr/bin/env python3
"""Static checks for map screens: read HTML, JS, TS and CSS source and flag
map-specific defects that a generic UI linter does not know about.

Checks (rule id, default severity):
  C01 high    attribution switched off or hidden, tile source or tileLayer without attribution
  C02 high    Mapbox logo hidden with CSS
  I10 high    feature attributes rendered as HTML (setHTML, innerHTML, bindPopup ...)
  I11 high    personal fields (owner, phone, email ...) shown in popups or labels with no role check
  S08 high    rainbow or jet colour ramp (wide hue sweep, lightness goes up and down)
  S09 high    ramp classes that merge under protan, deutan or tritan colour vision
  A06 high    label text against its halo, or panel text against its background, below 4.5:1
  T10 high    date-time formatted with no zone (local wall-clock time sent to a server)
  A04 medium  focus outline removed with no :focus-visible style anywhere
  A11 medium  control smaller than 24x24 px in CSS (low below 44 px, the mobile target)
  A13 medium  camera animation (flyTo, easeTo, view.animate) with no prefers-reduced-motion path
  A09 medium  looping animation or timer playback with no reduced-motion path or no pause
  A05 medium  drag-only handler (swipe, slider) with no keyboard or range-input alternative
  S14 low     data-driven layer with no legend that names it

It reads source, so findings are candidates: confirm each on the screen. Directory scans
skip test and story files (--include-tests reads them). --ramps checks colours read from a
rendered page (legend swatches) for S08/S09; --palettes checks data/palettes.csv.
Silence one on purpose with a comment on the same or previous line:
    // gis-lint: ignore[I10] trusted template

Python 3 standard library only.

Exit codes: 0 nothing at or above --fail-on (default medium), 1 findings,
2 bad arguments or unreadable input.
"""
import argparse
import bisect
import csv
import json
import math
import re
import sys
from pathlib import Path

EXTS = {".html", ".htm", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".css"}
SKIP_DIRS = {"node_modules", "dist", "build", ".git", "vendor", "__pycache__", ".next", "coverage"}
TEST_FILE = re.compile(r"\.(test|spec|stories)\.[cm]?[jt]sx?$|(^|[\\/])(__tests__|__mocks__|e2e|cypress)[\\/]")
SEVERITY = ["high", "medium", "low", "info"]

# Below these CIEDE2000 distances two ramp classes read as one (calibrated on
# data/palettes.csv: every palette marked cvd_safe=yes clears them).
MIN_DE_ORDERED = 4.0      # neighbouring classes of a sequential or diverging ramp
MIN_DE_CATEGORICAL = 4.0  # any two classes of a categorical scheme

# ---------------------------------------------------------------- colour maths

NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "lime": "#00ff00", "green": "#008000",
    "blue": "#0000ff", "yellow": "#ffff00", "cyan": "#00ffff", "aqua": "#00ffff", "magenta": "#ff00ff",
    "fuchsia": "#ff00ff", "orange": "#ffa500", "purple": "#800080", "violet": "#ee82ee", "navy": "#000080",
    "teal": "#008080", "maroon": "#800000", "olive": "#808000", "gray": "#808080", "grey": "#808080",
    "silver": "#c0c0c0", "indigo": "#4b0082",
}
COLOR_RE = re.compile(
    r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b"
    r"|rgba?\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*(?:,\s*[\d.]+\s*)?\)"
    r"|(?<=['\"])(?:" + "|".join(NAMED) + r")(?=['\"])", re.I)

# Machado, Oliveira and Fernandes (2009), severity 1.0, applied to linear RGB.
CVD_MATRICES = {
    "protan": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deutan": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritan": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def parse_color(s):
    """'#abc', '#aabbcc', '#aabbccdd', 'rgb(1,2,3)' or a basic name -> (r, g, b) in 0..1, else None."""
    s = s.strip().lower()
    s = NAMED.get(s, s)
    if s.startswith("#"):
        h = s[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) in (6, 8):
            try:
                return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
            except ValueError:
                return None
        return None
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", s)
    if m:
        return tuple(min(int(v), 255) / 255 for v in m.groups())
    return None


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb):
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def simulate(rgb, kind):
    """Colour as seen with full protan, deutan or tritan deficiency; returns linear RGB."""
    lin = [_lin(c) for c in rgb]
    if kind == "normal":
        return lin
    m = CVD_MATRICES[kind]
    return [min(1.0, max(0.0, sum(m[i][j] * lin[j] for j in range(3)))) for i in range(3)]


def lab(lin):
    r, g, b = lin
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116  # noqa: E731
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def de2000(l1, l2):
    """CIEDE2000 colour difference between two Lab triples."""
    L1, a1, b1 = l1
    L2, a2, b2 = l2
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    cm = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(cm ** 7 / (cm ** 7 + 25 ** 7)))
    a1p, a2p = a1 * (1 + g), a2 * (1 + g)
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dL, dC = L2 - L1, c2p - c1p
    dh = 0.0
    if c1p * c2p:
        dh = h2p - h1p
        if dh > 180:
            dh -= 360
        elif dh < -180:
            dh += 360
    dH = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))
    Lm, Cm = (L1 + L2) / 2, (c1p + c2p) / 2
    if c1p * c2p == 0:
        hm = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hm = (h1p + h2p) / 2
    else:
        hm = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    t = (1 - 0.17 * math.cos(math.radians(hm - 30)) + 0.24 * math.cos(math.radians(2 * hm))
         + 0.32 * math.cos(math.radians(3 * hm + 6)) - 0.20 * math.cos(math.radians(4 * hm - 63)))
    sl = 1 + 0.015 * (Lm - 50) ** 2 / math.sqrt(20 + (Lm - 50) ** 2)
    sc, sh = 1 + 0.045 * Cm, 1 + 0.015 * Cm * t
    rt = (-2 * math.sqrt(Cm ** 7 / (Cm ** 7 + 25 ** 7))
          * math.sin(math.radians(60 * math.exp(-(((hm - 275) / 25) ** 2)))))
    return math.sqrt((dL / sl) ** 2 + (dC / sc) ** 2 + (dH / sh) ** 2 + rt * (dC / sc) * (dH / sh))


def cvd_report(colors, ordered=True):
    """Smallest colour difference per vision type: neighbours for an ordered ramp, every pair otherwise.
    Returns {kind: (min_de, i, j)}."""
    rgbs = [parse_color(c) for c in colors]
    out = {}
    for kind in ("normal", "protan", "deutan", "tritan"):
        labs = [lab(simulate(c, kind)) for c in rgbs]
        pairs = [(i, i + 1) for i in range(len(labs) - 1)] if ordered else \
            [(i, j) for i in range(len(labs)) for j in range(i + 1, len(labs))]
        out[kind] = min(((de2000(labs[i], labs[j]), i, j) for i, j in pairs), default=(float("inf"), 0, 0))
    return out


def hue_of(rgb):
    """Hue in degrees, or None for greys and pastels (chroma under 0.35)."""
    r, g, b = rgb
    mx, mn = max(rgb), min(rgb)
    if mx - mn < 0.35:
        return None
    if mx == r:
        return (60 * ((g - b) / (mx - mn))) % 360
    if mx == g:
        return 60 * ((b - r) / (mx - mn)) + 120
    return 60 * ((r - g) / (mx - mn)) + 240


def is_spectral(colors):
    """Saturated hues in spectrum order, red to blue or back (red, orange, yellow, green, blue: a rainbow's order).
    A categorical set that happens to span the same hues (red, blue, green, orange) jumps around instead."""
    hs = [h - 360 if h > 330 else h for h in map(hue_of, filter(None, map(parse_color, colors))) if h is not None]
    if len(hs) < 4:
        return False
    steps = [b - a for a, b in zip(hs, hs[1:])]
    return all(d >= -10 for d in steps) or all(d <= 10 for d in steps)


def is_rainbow(colors):
    """A hue sweep through warm, green and blue whose lightness is not ordered: it rises and falls
    more than once (jet), or peaks on a saturated colour mid-ramp (classic rainbow, yellow brightest).
    Sequential ramps (monotonic lightness, viridis included) and diverging ones (one peak on a pale,
    near-neutral midpoint) pass."""
    rgbs = [parse_color(c) for c in colors]
    if len(rgbs) < 4:
        return False
    hues, saturated = [], []
    for rgb in rgbs:
        h = hue_of(rgb)  # greys and pastels do not make a rainbow
        saturated.append(h is not None)
        if h is not None:
            hues.append(h)
    if len(hues) < 4:
        return False
    # A rainbow runs through warm, green and blue hues; a blue-to-red diverging ramp skips green.
    bands = [any(h < 70 or h > 330 for h in hues), any(75 <= h <= 170 for h in hues), any(175 <= h <= 270 for h in hues)]
    if not all(bands):
        return False
    ls = [lab(simulate(c, "normal"))[0] for c in rgbs]
    turns, direction = 0, 0
    for a, b in zip(ls, ls[1:]):
        if abs(b - a) < 3:
            continue
        d = 1 if b > a else -1
        if direction and d != direction:
            turns += 1
        direction = d
    peak = max(range(len(ls)), key=ls.__getitem__)
    return turns >= 2 or (turns == 1 and 0 < peak < len(ls) - 1 and saturated[peak])


# ---------------------------------------------------------------- source helpers

class Source:
    def __init__(self, path, text):
        self.path = path
        self.text = text
        self.starts = [0] + [m.end() for m in re.finditer(r"\n", text)]
        self.lines = [ln.rstrip("\r") for ln in text.split("\n")]  # same breaks as `starts`; splitlines also cuts at \f, U+2028 ...
        suffix = Path(path).suffix.lower()
        if suffix == ".css":
            self.css = [(0, text)]
        else:
            self.css = [(m.start(1), m.group(1)) for m in re.finditer(r"<style[^>]*>(.*?)</style>", text, re.S | re.I)]

    def line(self, offset):
        return bisect.bisect_right(self.starts, offset)

    def ignored(self, line, rule):
        for n in (line, line - 1):
            if 1 <= n <= len(self.lines):
                m = re.search(r"gis-lint:\s*ignore\[([^\]]*)\]", self.lines[n - 1])
                if m and rule in [r.strip() for r in m.group(1).split(",")]:
                    return True
        return False


def match_bracket(text, start):
    """Index just past the bracket that closes text[start] ('(' '[' or '{'), skipping strings."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack, i, quote = [], start, None
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c in pairs:
            stack.append(pairs[c])
        elif stack and c == stack[-1]:
            stack.pop()
            if not stack:
                return i + 1
        i += 1
    return len(text)


def css_rules(src):
    """(selector, declarations dict, offset of the selector) for each innermost CSS block."""
    for base, css in src.css:
        clean = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group()), css, flags=re.S)
        for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", clean):
            decls = {}
            for d in m.group(2).split(";"):
                k, _, v = d.partition(":")
                if v.strip():
                    decls[k.strip().lower()] = v.strip()
            sel = m.group(1).strip()
            yield sel, decls, base + m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))


def px(value):
    m = re.match(r"\s*([\d.]+)px\b", value or "")
    return float(m.group(1)) if m else None


# ---------------------------------------------------------------- checks

READDS = re.compile(r"attributioncontrol\s*\(|control\.attribution\s*\(|new\s+(?:ol\.control\.)?attribution\s*\(|customattribution", re.I)
OPTIONS_VAR = re.compile(r",\s*[A-Za-z_$][\w$.]*(?:\([^()]*\))?\s*\)$")  # tileLayer(url, opts): options defined elsewhere


def check_attribution(src, add, readds=None):
    """readds: whether any scanned file adds the attribution control back (None: look in this file only)."""
    t = src.text
    if readds is None:
        readds = READDS.search(t)
    for m in re.finditer(r"\battribution(?:Control)?\s*:\s*false\b", t):
        if not readds:
            add("C01", "high", m.start(), "Attribution control switched off and never added back")
    for m in re.finditer(r"\bL\.tileLayer(?:\.wms)?\s*\(", t):
        args = t[m.end() - 1:match_bracket(t, m.end() - 1)]
        if "attribution" not in args and not OPTIONS_VAR.search(args):
            add("C01", "high", m.start(), "L.tileLayer without an attribution option")
    for m in re.finditer(r"\baddSource\s*\(", t):
        args = t[m.end() - 1:match_bracket(t, m.end() - 1)]
        if re.search(r"\btiles\s*:|\burl\s*:\s*['\"`](?:https?:|mapbox:|pmtiles:)", args) and "attribution" not in args:
            if re.search(r"type\s*:\s*['\"](?:raster|vector|raster-dem)", args):
                add("C01", "medium", m.start(), "Tile source added without an attribution string")
    hidden = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\.0+)?\s*(?:!important)?$")
    for sel, decls, off in css_rules(src):
        body = ";".join(f"{k}:{v}" for k, v in decls.items())
        if not any(hidden.search(f"{k}:{v}") for k, v in decls.items()):
            continue
        if re.search(r"ctrl-attrib|control-attribution|ol-attribution|cesium-widget-credits|cesium-credit", sel):
            add("C01", "high", off, f"CSS hides the attribution ({sel.strip()[:60]})")
        elif re.search(r"ctrl-logo", sel) and body:
            add("C02", "high", off, f"CSS hides the Mapbox logo ({sel.strip()[:60]})")


HTML_SINK = re.compile(r"\.(setHTML|bindPopup|bindTooltip|setContent|insertAdjacentHTML)\s*\(|\.(innerHTML|outerHTML)\s*\+?=(?!=)")
FEATURE_DATA = re.compile(r"\bproperties\b|\bfeature\b|\.get\s*\(\s*['\"]|\bfeatures\s*\[|\battributes\b")
SAFE = re.compile(r"escape|sanitiz|DOMPurify|purify|textContent|encodeHTML|he\.encode", re.I)


def statement_end(t, i):
    """Index where the expression starting at t[i] ends: a ';' or a line break outside strings and brackets.
    A line that ends in an operator or comma, or is continued by '.', an operator or a comma, goes on."""
    depth, quote = 0, None
    while i < len(t):
        c = t[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = None
        elif c in "'\"`":
            quote = c
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            if depth == 0:
                return i
            depth -= 1
        elif depth == 0 and c == ";":
            return i
        elif depth == 0 and c == "\n":
            prev, nxt = t[:i].rstrip()[-1:], t[i:].lstrip()[:1]
            if prev not in tuple("=+-*/%&|?:,<>") and nxt not in tuple(".+?:|&,"):
                return i
        i += 1
    return len(t)


def check_html_sinks(src, add):
    t = src.text
    for m in HTML_SINK.finditer(t):
        if m.group(1):
            arg = t[m.end() - 1:match_bracket(t, m.end() - 1)]
        else:
            arg = t[m.end():statement_end(t, m.end())]
        if FEATURE_DATA.search(arg) and not SAFE.search(arg):
            add("I10", "high", m.start(), f"Feature attributes rendered as HTML via {m.group(1) or m.group(2)}; use text nodes or sanitize")


PII_STEM = r"(?:owner(?:_?name)?|phone|mobile|tel(?:ephone)?|e_?mail|ssn|national_?id|passport|dob|date_?of_?birth|birth_?date|first_?name|last_?name|full_?name|surname|home_?address|contact)"
# the stem alone, or with a _suffix or CamelCase suffix (phone_number, emailAddress), but not a longer word (telemetry)
PII = PII_STEM + r"(?:_[A-Za-z0-9_]*|(?-i:[A-Z][A-Za-z0-9]*))?(?![A-Za-z0-9_])"
# .get('email') is feature data only on a feature-like object (OpenLayers feature.get), not form.get or params.get
FEATURE_OBJ = r"\b(?:\w*feature\w*|props?|properties|attributes|attrs?|f|row|record)(?:\[[^\]]*\])?"
PII_ACCESS = re.compile(r"properties\s*\.\s*(" + PII + r")|properties\s*\[\s*['\"](" + PII + r")['\"]|"
                        + FEATURE_OBJ + r"\s*\.get\s*\(\s*['\"](" + PII + r")['\"]|\[\s*['\"]get['\"]\s*,\s*['\"](" + PII + r")['\"]", re.I)
DISPLAY = re.compile(r"popup|tooltip|textContent|innerText|innerHTML|setText|setHTML|bindPopup|text-field|append|label", re.I)
ROLE = re.compile(r"role|permission|canView|can\(|isAdmin|hasRole|authori[sz]", re.I)


def check_pii(src, add):
    for i, line in enumerate(src.lines, 1):
        fields = sorted({next(g for g in m.groups() if g).lower() for m in PII_ACCESS.finditer(line)})
        if not fields or not DISPLAY.search(line):
            continue
        context = "\n".join(src.lines[max(0, i - 6):i])
        if ROLE.search(context):
            continue
        add("I11", "high", src.starts[i - 1], f"Personal field(s) {', '.join(fields)} shown to every user; gate by role or drop")


RAMP_START = re.compile(r"\[\s*['\"](interpolate(?:-hcl|-lab)?|step|match)['\"]")
LIST_START = re.compile(r"\b(stops|colors|colours|ramp|palette|scheme)\s*[:=]\s*\[|\.range\s*\(\s*\[")
ORDER_SIGNAL = re.compile(r"interpolate|sequential|diverging|gradient|\bramp\b|scale(?:Linear|Quantize|Threshold|Sequential)", re.I)
MAX_CLASSES = 12  # a longer list is a sampled continuous ramp or a theme, not classes to tell apart


def extract_ramps(src):
    """(offset, kind, colours) for each colour expression: ordered for interpolate/step/stops/arrays and
    ternary getColor chains, categorical for match."""
    t, found = src.text, []
    for m in RAMP_START.finditer(t):
        body = t[m.start():match_bracket(t, m.start())]
        cols = [c.group() for c in COLOR_RE.finditer(body)]
        if len(cols) >= 2:
            found.append((m.start(), "categorical" if m.group(1) == "match" else "ordered", cols))
    for m in LIST_START.finditer(t):
        start = t.index("[", m.start())
        end = match_bracket(t, start)
        cols = [c.group() for c in COLOR_RE.finditer(t[start:end])]
        if len(cols) < 3 or any(abs(o - start) < 3 for o, _, _ in found):
            continue
        # `colors`, `palette` and `scheme` are ordered only with a ramp signal nearby or in a rainbow's hue order;
        # otherwise they are categories, checked pair by pair and never as a rainbow.
        ordered = m.group(1) in (None, "ramp", "stops") or ORDER_SIGNAL.search(t[max(0, m.start() - 100):end + 200]) or is_spectral(cols)
        if not ordered and (len(cols) > MAX_CLASSES or all(max(c) - min(c) < 0.08 for c in map(parse_color, cols))):
            continue  # a theme list or a run of greys is not a class scheme
        found.append((m.start(), "ordered" if ordered else "categorical", cols))
    for m in re.finditer(r"(?:return|=)\s*[^;{}]*?\?\s*['\"]#[0-9a-fA-F]{3,8}['\"][^;{}]*;", t):
        cols = [c.group() for c in COLOR_RE.finditer(m.group())]
        if len(cols) >= 3:
            found.append((m.start(), "ordered", cols))
    return found


def check_ramps(src, add):
    for off, kind, cols in extract_ramps(src):
        if kind == "ordered" and is_rainbow(cols):
            add("S08", "high", off, f"Rainbow/jet ramp ({' '.join(cols[:6])}); use a perceptually ordered ramp from palettes.csv")
            continue  # S09 on a rainbow repeats the same fix
        if kind == "ordered" and len(cols) > MAX_CLASSES:
            continue  # sampled continuous ramp: neighbours differ little by design
        rep = cvd_report(cols, ordered=(kind == "ordered"))
        limit = MIN_DE_ORDERED if kind == "ordered" else MIN_DE_CATEGORICAL
        bad = [(k, v) for k, v in rep.items() if v[0] < limit]
        if bad:
            k, (de, i, j) = min(bad, key=lambda kv: kv[1][0])
            who = "every viewer" if rep["normal"][0] < limit else f"{k} vision"
            add("S09", "high", off, f"Classes {cols[i]} and {cols[j]} merge for {who} (dE {de:.1f} < {limit}); "
                                    "pick a CVD-safe palette or add labels/patterns")


def check_contrast(src, add):
    t = src.text
    for m in re.finditer(r"\bpaint\s*:\s*\{", t):
        body = t[m.end() - 1:match_bracket(t, m.end() - 1)]
        tc = re.search(r"['\"]text-color['\"]\s*:\s*['\"]([^'\"]+)['\"]", body)
        hc = re.search(r"['\"]text-halo-color['\"]\s*:\s*['\"]([^'\"]+)['\"]", body)
        hw = re.search(r"['\"]text-halo-width['\"]\s*:\s*([\d.]+)", body)
        if tc and hc and (not hw or float(hw.group(1)) > 0):
            a, b = parse_color(tc.group(1)), parse_color(hc.group(1))
            if a and b and contrast(a, b) < 4.5:
                add("A06", "high", m.start(), f"Label {tc.group(1)} on halo {hc.group(1)} is {contrast(a, b):.1f}:1, below 4.5:1")
    for sel, decls, off in css_rules(src):
        fg = parse_color(decls.get("color", ""))
        bg = parse_color(decls.get("background-color", "") or decls.get("background", ""))
        if not (fg and bg) or "rgba" in decls.get("background", "") + decls.get("background-color", ""):
            continue
        size = px(decls.get("font-size"))
        bold = decls.get("font-weight", "") in ("bold", "700", "800", "900")
        need = 3.0 if size and (size >= 24 or (bold and size >= 18.66)) else 4.5
        ratio = contrast(fg, bg)
        if ratio < need:
            add("A06", "high", off, f"Text {decls['color']} on {decls.get('background-color') or decls.get('background')} "
                                    f"is {ratio:.1f}:1 in '{sel[:50]}', below {need}:1")


INTERACTIVE = re.compile(r"(?<![\w-])(button|input|select|summary|a)(?![\w-])|\[role=['\"]?(?:button|slider|tab|switch)|"
                         r"(?:^|[\s.>#])[\w-]*(?:btn|button|ctrl|control|toggle|handle|thumb|chip)[\w-]*", re.I)


NO_OUTLINE = re.compile(r"\s*(none|0)(px)?\s*(!important)?\s*$")


def check_css_a11y(srcs, add_for):
    focus_visible = False
    rules = []
    for src in srcs:
        for sel, decls, off in css_rules(src):
            rules.append((src, sel, decls, off))
            # a :focus or :focus-visible rule replaces the outline only if it draws something
            if ":focus" in sel and any(k in decls and not NO_OUTLINE.match(decls[k])
                                       for k in ("outline", "box-shadow", "border", "border-color", "outline-color")):
                focus_visible = True
    for src, sel, decls, off in rules:
        add = add_for(src)
        outline = decls.get("outline", decls.get("outline-style", ""))
        if NO_OUTLINE.match(outline) and not focus_visible and ":not(:focus-visible)" not in sel \
                and (":focus" in sel or INTERACTIVE.search(sel) or sel.strip() in ("*", "*:focus")):
            add("A04", "medium", off, f"'{sel[:50]}' removes the focus outline and no :focus-visible style replaces it")
        # Slider thumbs and drag handles are parts of a larger control (WCAG 2.5.8 measures the control).
        if not INTERACTIVE.search(sel) or re.search(r"::?(before|after|placeholder)|-track|thumb|handle", sel):
            continue
        w = max(filter(None, (px(decls.get("width")), px(decls.get("min-width")))), default=None)
        h = max(filter(None, (px(decls.get("height")), px(decls.get("min-height")))), default=None)
        sizes = [v for v in (w, h) if v is not None]
        if not sizes:
            continue
        small = min(sizes)
        if small < 24:
            add("A11", "medium", off, f"'{sel[:50]}' is {small:g}px, below the 24x24 px minimum (WCAG 2.5.8)")
        elif small < 44:
            add("A11", "low", off, f"'{sel[:50]}' is {small:g}px; 44 px is the touch target on mobile")


CAMERA = re.compile(r"\.(flyTo|easeTo|flyToBounds|panTo|zoomTo|rotateTo)\s*\(|\bview\.animate\s*\(|camera\.flyTo\s*\(")
CSS_LOOP = re.compile(r"animation(?:-iteration-count)?\s*:[^;{}]*\binfinite\b")
TIMER = re.compile(r"\b(?:setInterval|requestAnimationFrame)\s*\(")
# A timer is playback or animation only when it drives something that moves; polling and "updated 5 min ago" tickers
# are timers too. ponytail: looks at the call and the 200 characters before it, so a poll right after a play handler is a false alarm.
PLAYBACK = re.compile(r"\bplay|(?-i:[a-z]Play)|animat|\bstep|slider|timeline|scrub|\bframe\b|flyTo|easeTo|setBearing|setFilter|"
                      r"setPaintProperty|bearing|rotat|\bspin|advance|replay", re.I)


def check_motion(srcs, add_for):
    reduced = any(re.search(r"prefers-reduced-motion", s.text) for s in srcs)
    paused = any(re.search(r"clearInterval|cancelAnimationFrame|\bpause\b|\bstop\b", s.text, re.I) for s in srcs)
    for s in srcs:
        add, t = add_for(s), s.text
        if not reduced:
            for cam in CAMERA.finditer(t):
                add("A13", "medium", cam.start(), f"Camera animation ({cam.group().strip('.(')}) with no prefers-reduced-motion path; use jumpTo when reduced")
        timers = [m.start() for m in TIMER.finditer(t)
                  if PLAYBACK.search(t[max(0, m.start() - 200):m.start()] + t[m.end() - 1:match_bracket(t, m.end() - 1)])]
        if not reduced:
            for off in [m.start() for m in CSS_LOOP.finditer(t)] + timers:
                add("A09", "medium", off, "Looping animation or timer playback with no prefers-reduced-motion path")
        if not paused:
            for off in timers:
                add("A13", "medium", off, "Continuous playback with no pause or stop control")


DRAG_MOVE = re.compile(r"addEventListener\s*\(\s*['\"](?:mousemove|pointermove|touchmove)['\"]|\.on\s*\(\s*['\"]drag['\"]|onPointerMove|onMouseMove")
DRAG_DOWN = re.compile(r"pointerdown|mousedown|touchstart", re.I)  # also matches onPointerDown, onMouseDown, onTouchStart
DRAG_CONTEXT = re.compile(r"swipe|slider|divider|drag|scrub|split|compare|curtain", re.I)


def check_drag(srcs, add_for):
    """A move handler is a drag when the file also handles pointer-down or its line names a swipe or slider;
    hover tooltips and coordinate read-outs listen to the same move events."""
    keyboard = any(re.search(r"keydown|keyup|keypress|type=['\"]range|role=['\"]slider|onKeyDown", s.text, re.I) for s in srcs)
    if keyboard:
        return
    for s in srcs:
        t = s.text
        has_down = DRAG_DOWN.search(t)
        for m in DRAG_MOVE.finditer(t):
            end = t.find("\n", m.end())
            if has_down or DRAG_CONTEXT.search(t[t.rfind("\n", 0, m.start()) + 1:len(t) if end < 0 else end]):
                add_for(s)("A05", "medium", m.start(), "Drag-only handler (swipe, slider or handle) with no keyboard or range-input alternative")


def check_legends(srcs, add_for):
    text = "\n".join(s.text for s in srcs)
    legend_lines = [ln for s in srcs for ln in s.lines if re.search(r"legend", ln, re.I)]
    has_legend = bool(legend_lines)
    layers = []
    for s in srcs:
        for m in re.finditer(r"\baddLayer\s*\(\s*\{", s.text):
            body = s.text[m.end() - 1:match_bracket(s.text, m.end() - 1)]
            lid = re.search(r"\bid\s*:\s*['\"]([^'\"]+)['\"]", body)
            paint = re.search(r"\bpaint\s*:\s*\{", body)
            if not (lid and paint):
                continue
            pbody = body[paint.end() - 1:match_bracket(body, paint.end() - 1)]
            if re.search(r"['\"](get|interpolate|step|match)['\"]", pbody):
                layers.append((s, m.start(), lid.group(1)))
        for m in re.finditer(r"\bnew\s+\w+Layer\s*\(\s*\{", s.text):  # deck.gl
            body = s.text[m.end() - 1:match_bracket(s.text, m.end() - 1)]
            lid = re.search(r"\bid\s*:\s*['\"]([^'\"]+)['\"]", body)
            if lid and re.search(r"get\w*Color\s*:\s*(?:\(|\w+\s*=>|function)", body):
                layers.append((s, m.start(), lid.group(1)))
    for s, off, lid in layers:
        named = any(lid in ln for ln in legend_lines) or re.search(r"data-layer\s*=\s*['\"]" + re.escape(lid), text)
        if named or (has_legend and len(layers) == 1):
            continue
        msg = f"Data-driven layer '{lid}' has no legend" if not has_legend else f"No legend entry names layer '{lid}'"
        add_for(s)("S14", "low", off, msg)


FMT = re.compile(r"\b(?:format|formatDate|toFormat)\s*\(\s*(?:[^,()'\"`]+,\s*)?(['\"`])((?:(?!\1).)*)\1")


def check_time(src, add):
    for m in FMT.finditer(src.text):
        fmt = m.group(2)
        bare = re.sub(r"'[^']*'|\[[^\]]*\]", "", fmt)  # drop quoted literals like 'T' or [T]
        zone = re.search(r"[ZXxO]", bare) or re.search(r"\[Z\]|'Z'", fmt)
        if re.search(r"[Yy]{2,4}", bare) and "HH" in bare and not zone:
            add("T10", "high", m.start(), f"Date-time format '{fmt}' has no zone; send UTC with Z (toISOString) or an offset")


# ---------------------------------------------------------------- driver

def collect(paths, include_tests=False):
    """Source files under the given paths. In directories, test and story files are skipped unless
    include_tests (their fixtures hold made-up colours and data); a file named directly is always read."""
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in EXTS and f.is_file()
                            and not SKIP_DIRS.intersection(f.relative_to(p).parts) and not f.name.endswith(".min.js")
                            and (include_tests or not TEST_FILE.search(str(f.relative_to(p)))))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(str(p))
    return files


def lint_sources(srcs):
    findings = []

    def add_for(src):
        def add(rule, severity, offset, message):
            line = src.line(offset)
            if src.ignored(line, rule):
                return
            f = {"file": src.path, "line": line, "rule": rule, "severity": severity, "message": message}
            if f not in findings:
                findings.append(f)
        return add

    readds = any(READDS.search(s.text) for s in srcs)
    for s in srcs:
        add = add_for(s)
        check_attribution(s, add, readds)
        check_html_sinks(s, add)
        check_pii(s, add)
        check_ramps(s, add)
        check_contrast(s, add)
        check_time(s, add)
    check_css_a11y(srcs, add_for)
    check_motion(srcs, add_for)
    check_drag(srcs, add_for)
    check_legends(srcs, add_for)
    findings.sort(key=lambda f: (SEVERITY.index(f["severity"]), f["file"], f["line"]))
    return findings


def lint_text(text, name="snippet.html"):
    """Lint one in-memory source; used by tests."""
    return lint_sources([Source(name, text)])


def lint_paths(paths, include_tests=False):
    return lint_sources([Source(str(f), f.read_text(encoding="utf-8", errors="replace"))
                         for f in collect(paths, include_tests)])


def lint_ramps(items):
    """S08/S09 on colour ramps read from a rendered page (legend swatches, gradient stops).
    items: [{"name": str, "colors": [css colour, ...], "kind": "ordered" | "categorical"}].
    Returns findings with the ramp name in place of file and line."""
    findings = []
    for it in items:
        name = str(it.get("name") or "ramp")
        cols = [c for c in it.get("colors", []) if parse_color(str(c))]
        if len(cols) < 2:
            continue
        ordered = it.get("kind", "ordered") != "categorical"
        f = {"file": name, "line": 0, "colors": cols}
        if ordered and is_rainbow(cols):
            findings.append({**f, "rule": "S08", "severity": "high",
                             "message": f"Rainbow/jet ramp ({' '.join(cols[:6])}); use a perceptually ordered ramp"})
            continue
        rep = cvd_report(cols, ordered)
        limit = MIN_DE_ORDERED if ordered else MIN_DE_CATEGORICAL
        bad = [(k, v) for k, v in rep.items() if v[0] < limit]
        if bad:
            k, (de, i, j) = min(bad, key=lambda kv: kv[1][0])
            who = "every viewer" if rep["normal"][0] < limit else f"{k} vision"
            findings.append({**f, "rule": "S09", "severity": "high",
                             "message": f"Classes {cols[i]} and {cols[j]} merge for {who} (dE {de:.1f} < {limit})"})
    return findings


def check_palettes(path):
    """Rows of (id, cvd_safe label, kind, worst vision, min dE, passes)."""
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            cols = [c.strip() for c in r["stops_hex"].split(";") if c.strip()]
            ordered = r["type"] != "qualitative"
            rep = cvd_report(cols, ordered)
            kind, (de, _, _) = min(((k, v) for k, v in rep.items() if k != "normal"), key=lambda kv: kv[1][0])
            limit = MIN_DE_ORDERED if ordered else MIN_DE_CATEGORICAL
            rows.append({"id": r["id"], "cvd_safe": r["cvd_safe"], "kind": "ordered" if ordered else "categorical",
                         "worst": kind, "min_de": round(de, 1), "passes": de >= limit})
    return rows


def render(findings, nfiles):
    out = [f"{f['file']}:{f['line']}  {f['severity']:<6} {f['rule']:<4} {f['message']}" for f in findings]
    counts = {s: sum(f["severity"] == s for f in findings) for s in SEVERITY[:3]}
    out.append(f"{nfiles} file(s), {len(findings)} finding(s): " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Static map-screen checks (attribution, legends, ramps, popups, time, a11y).")
    ap.add_argument("paths", nargs="*", help="Files or directories to scan (.html .js .ts .jsx .tsx .vue .svelte .css)")
    ap.add_argument("--json", action="store_true", help="Machine-readable output")
    ap.add_argument("--fail-on", choices=SEVERITY[:3], default="medium", help="Lowest severity that makes the exit code 1 (default medium)")
    ap.add_argument("--include-tests", action="store_true", help="Also scan *.test.*, *.spec.*, *.stories.* and __tests__ files in directories")
    ap.add_argument("--ramps", metavar="JSON", help="Check colour ramps read from a page instead of code: a JSON file ('-' for stdin) "
                                                  "holding [{name, colors, kind: ordered|categorical}]; prints S08/S09 findings")
    ap.add_argument("--palettes", metavar="CSV", help="Check every palette in a palettes.csv for colour-vision merges instead of scanning code; "
                                                     "exit 1 if a palette marked cvd_safe=yes fails")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.palettes:
        try:
            rows = check_palettes(args.palettes)
        except (OSError, KeyError) as e:
            print(f"Cannot read palettes: {e}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for r in rows:
                flag = "ok  " if r["passes"] else ("FAIL" if r["cvd_safe"] == "yes" else "warn")
                print(f"{flag} {r['id']:<30} cvd_safe={r['cvd_safe']:<8} {r['kind']:<11} min dE {r['min_de']:>5} ({r['worst']})")
            below = [r for r in rows if not r["passes"]]
            wrong = [r["id"] for r in below if r["cvd_safe"] == "yes"]
            print(f"{len(rows)} palettes, {len(below)} merge under colour-vision deficiency"
                  + (f"; marked cvd_safe=yes but merge: {', '.join(wrong)}" if wrong else "; none of them is marked cvd_safe=yes"))
        return 1 if any(r["cvd_safe"] == "yes" and not r["passes"] for r in rows) else 0
    if args.ramps:
        try:
            raw = sys.stdin.read() if args.ramps == "-" else Path(args.ramps).read_text(encoding="utf-8")
            items = json.loads(raw)
            if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
                raise ValueError("expected a JSON list of {name, colors, kind}")
        except (OSError, ValueError) as e:
            print(f"Cannot read ramps: {e}", file=sys.stderr)
            return 2
        findings = lint_ramps(items)
        print(json.dumps(findings, indent=2) if args.json else render(findings, len(items)).replace("file(s)", "ramp(s)"))
        return 1 if findings else 0
    if not args.paths:
        ap.error("give files or directories to scan, or --ramps JSON, or --palettes CSV")
    try:
        files = collect(args.paths, args.include_tests)
        findings = lint_paths(files)
    except (OSError, FileNotFoundError) as e:
        print(f"Cannot read {e}", file=sys.stderr)
        return 2
    print(json.dumps(findings, indent=2) if args.json else render(findings, len(files)))
    limit = SEVERITY.index(args.fail_on)
    return 1 if any(SEVERITY.index(f["severity"]) <= limit for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
