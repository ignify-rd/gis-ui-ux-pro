#!/usr/bin/env python3
"""Check chart blocks (app_report/1 style JSON) against the chart rules.

    python chart_lint.py report.json|- [...] [--json] [--fail-on high|medium|low]

Input: one block, a list of blocks, or a document with `blocks`. Block types
chart, ranking and composition are checked; others are ignored. Chart limits
come from data/charts.csv; only what the block itself proves is reported.

Checks (rule id, severity):
  G02 medium  kind that does not fit the intent, unknown kind (low: no intent to check)
  G04 medium  too many lines
  G05 medium  too many series in a stack or cluster
  G07 high    too many parts, parts not adding to one whole, negative part, "Other" largest
  G08 medium  ranking bars not sorted by value
  G09 high    line joining or drawing a value on a date the block marks as unobserved
  G10 high    two y axes
  G11 medium  too few points for a trend or comparison
  G13 low     detection-count trend with no coverage column
  G14 high    unobserved date plotted as zero
  G16 high    unmarked low-confidence row heading a ranking

Python 3 standard library only. Exit codes: 0 nothing at or above --fail-on
(default medium), 1 findings, 2 bad arguments or unreadable input.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

from core import load_rows
from data_profile import DATE_RE

SEVERITY = ["high", "medium", "low"]
TYPES = ("chart", "ranking", "composition")
BLOCK_TYPES = (*TYPES, "heading", "text", "metrics", "table", "map", "verdict", "widget")
FITS = {"line": {"trend"}, "bar": {"trend", "compare", "share", "distribution"}, "rose": {"direction"},
        "ranking": {"compare"}, "composition": {"share"}}
PERIOD_RE = re.compile(r"^\d{4}-(\d{2}|W\d{2})$")
COVERAGE = re.compile(r"^((valid|clear|coverage)(_pct|_percent|_frac|_fraction|_share)?|observed|(n_)?(observations|scenes|passes|images))$", re.I)
CLOUD = re.compile(r"^cloud(_cover)?(_pct|_percent|_frac|_fraction)?$", re.I)
DETECTIONS = re.compile(r"(?<![a-z])(detect(ed|ions?)|vessels?|ships?|plumes?|events?|alerts?|fires?|arriv(ed|als?)|depart(ed|ures?))"
                        r"((?![a-z])|(?-i:(?=[A-Z][a-z])))", re.I)  # word end, or a camelCase hump
PERCENT_KEY = re.compile(r"(^|_)(pct|percent|share)(_|$)", re.I)
ORDINAL = re.compile(  # whole labels with a natural order: number-led classes, months, weekdays, size classes
    r"\W*\d.*|(under|over|above|below|up to|less than|more than) \d.*|(class|grade|level|tier|stage|category) (\d+|[a-z])"
    r"|(jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?|sep(t(ember)?)?|oct(ober)?|nov(ember)?|dec(ember)?)([ -]\d{4})?"
    r"|mon(day)?|tue(s(day)?)?|wed(nesday)?|thu(r(s(day)?)?)?|fri(day)?|sat(urday)?|sun(day)?"
    r"|(very )?(low|medium|moderate|high|small|large)([ -](low|medium|moderate|high|small|large))?"
    r"( (density|confidence|risk|severity|vegetation))?( \([^)]*\d[^)]*\))?", re.I)


def num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def text(v):
    return str(v.get("en", "")) if isinstance(v, dict) else str(v)


def is_other(label):
    return text(label).strip().lower() in ("other", "others")


def read_block(block):
    """(kind, x key, x format, series dicts, rows); ValueError when the block carries no data."""
    x = block.get("x") or {}
    x = x if isinstance(x, dict) else {"key": x}
    series = [s if isinstance(s, dict) else {"key": s} for s in block.get("series") or []]
    if block["type"] == "chart":
        kind, rows = block.get("kind"), block.get("rows")
        complete = kind and x.get("key") and series
    else:
        kind, rows = block["type"], block.get("rows", block.get("items"))
        x, series, complete = x or {"key": "label"}, series or [{"key": "value"}], True
    if not complete or not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"{block['type']} block without kind, x, series and data rows (a report spec? lint the built document)")
    return kind, x["key"], x.get("format"), series, rows


def chart_id(kind, style, dated, n_series, stacked, intent, n_rows):
    """The charts.csv row whose limits apply, or None."""
    if kind == "line":
        return "line"
    if kind == "rose":
        return "wind-rose"
    if kind == "ranking":
        return "ranked-bar"
    if kind == "composition":
        return "donut" if style == "donut" else "share-bar"
    if n_series > 1:
        if not stacked:
            return "grouped-bar"
        return "share-bar" if intent == "share" and n_rows == 1 else "stacked-column"
    if dated:
        return "column-period"
    return {"share": "share-bar", "distribution": None}.get(intent, "ranked-bar")


def check_block(block, add, charts):
    kind, xkey, xformat, series, rows = read_block(block)
    if kind not in FITS:
        return add("G02", "medium", f"Unknown chart kind {kind!r}; not checked")
    keys = [s["key"] for s in series]
    xs = [r.get(xkey) for r in rows if r.get(xkey) is not None]
    dated = bool(xs) and (xformat == "date" or all(DATE_RE.match(str(v)) or PERIOD_RE.match(str(v)) for v in xs))
    stacked = kind == "bar" and bool(block.get("stacked")) and len(keys) > 1
    clustered = kind == "bar" and len(keys) > 1 and not stacked

    intent = block.get("intent")
    if intent:
        if intent not in FITS[kind] or (clustered and intent == "share"):
            add("G02", "medium", f"A {'clustered ' if clustered else ''}{kind} chart does not answer a {intent} question")
    elif kind in ("rose", "ranking", "composition"):
        intent = next(iter(FITS[kind]))
    elif len(keys) == 1 or kind == "line":
        intent = "trend" if dated else "compare" if kind == "bar" else None
    if not intent:
        add("G02", "low", "No `intent`, and the block does not imply one; intent checks skipped")

    points = [r for r in rows if any(num(r.get(k)) is not None for k in keys)]
    name = chart_id(kind, block.get("kind") or block.get("style"), dated, len(keys), stacked, intent, len(rows))
    share = intent == "share" or kind == "composition"
    if name:
        limits = {c: int(charts[name][c]) if charts[name][c] else None for c in ("max_series", "max_parts", "min_points")}
        n_parts = sum(any(num(r.get(k)) is not None for r in rows) for k in keys) if stacked else len(points)
        parted = name in ("share-bar", "donut")  # min_points counts parts here, dates or items elsewhere
        n = n_parts if parted else len({str(r.get(xkey, i)) for i, r in enumerate(points)})
        if limits["min_points"] and n < limits["min_points"]:
            add("G07" if parted else "G11", "high" if parted else "medium",
                f"{n} point(s); {name} needs {limits['min_points']}: {charts[name]['instead']}")
        if limits["max_series"] and len(keys) > limits["max_series"]:
            add("G04" if kind == "line" else "G05", "medium", f"{len(keys)} series; {name} holds {limits['max_series']}")
        if limits["max_parts"] and n_parts > limits["max_parts"]:
            rule, severity = ("G05", "medium") if name == "stacked-column" else ("G07", "high")
            add(rule, severity, f"{n_parts} parts; {name} holds {limits['max_parts']}: group the rest as Other")

    if stacked or share:
        check_parts(block, add, xkey, series, rows, stacked, share)

    if name == "ranked-bar" and intent == "compare":
        ranked = [r for r in points if not is_other(r.get(xkey, ""))]
        values = [num(r.get(keys[0])) for r in ranked]
        if values not in (sorted(values), sorted(values, reverse=True)) \
                and not all(ORDINAL.fullmatch(text(r.get(xkey, "")).strip()) for r in ranked):
            add("G08", "medium", "Bars are not ordered by value")
        check_confidence(add, xkey, keys, points)

    axes = {s.get("axis") or s.get("yAxis") or s.get("yAxisId") for s in series} - {None}
    if len(axes) > 1 or block.get("y2") or block.get("secondary_axis"):
        add("G10", "high", "Two y axes on one chart; split it")

    joins = any(b.get(k) for b in [block, *series] for k in ("connectNulls", "connect_nulls"))
    if kind == "line" and joins and any(r.get(k) is None for r in rows for k in keys):
        add("G09", "high", "Line joins the points across a missing value")

    covered = False
    # a plotted 0 % coverage is a real value, not a measure; plotted `observed` numbers are measured values
    measures = [k for k in keys if k.lower() == "observed" or not (COVERAGE.match(k) or CLOUD.match(k))]
    for r in rows:
        cover = {k: v for k, v in r.items() if (COVERAGE.match(k) or CLOUD.match(k)) and isinstance(v, (int, float))
                 and (k.lower() != "observed" or k not in keys or isinstance(v, bool))}
        covered = covered or bool(cover)
        # fully clouded (1 as a fraction, 100 as percent) or zero coverage (False == 0)
        if not any(v == ((1 if "_frac" in k.lower() else 100) if CLOUD.match(k) else 0) for k, v in cover.items()):
            continue
        if any(num(r.get(k)) == 0 for k in measures):
            add("G14", "high", f"{r.get(xkey)} has no observation but is plotted as zero")
        elif kind == "line" and any(num(r.get(k)) is not None for k in measures):
            add("G09", "high", f"{r.get(xkey)} has no observation but the line has a value there")

    counts = [num(r.get(k)) for r in points for k in keys if num(r.get(k)) is not None]
    if (intent == "trend" and dated and not covered and counts and all(v >= 0 and v == int(v) for v in counts)
            and any(DETECTIONS.search(f"{s['key']} {text(s.get('label', ''))}") for s in series)):
        add("G13", "low", "Detection counts with no clear-coverage or observation column beside them")


def check_parts(block, add, xkey, series, rows, stacked, share):
    keys = [s["key"] for s in series]
    if stacked:
        parts = [(s.get("label") or s["key"], sum(num(r.get(s["key"])) or 0 for r in rows)) for s in series]
    else:
        parts = [(r.get(xkey, ""), num(r.get(keys[0]))) for r in rows]
        parts = [(label, v) for label, v in parts if v is not None]
    other = sum(v for label, v in parts if is_other(label))
    named = [v for label, v in parts if not is_other(label)]
    if other and named and other > max(named):
        add("G07", "high", '"Other" is the largest part')
    if not share:
        return
    if any(v < 0 for _, v in parts):
        add("G07", "high", "A share chart cannot hold a negative part")
    percent = block.get("unit") == "%" or block.get("format") == "percent" or all(PERCENT_KEY.search(k) for k in keys)
    total = num(block.get("total")) or (100 if percent else None)
    if total is None or not parts:
        return
    sums = [sum(num(r.get(k)) or 0 for k in keys) for r in rows] if stacked else [sum(v for _, v in parts)]
    wholes = (total, 1) if percent else (total,)
    off = [s for s in sums if s and not any(math.isclose(s, w, rel_tol=0.015) for w in wholes)]
    if off:
        add("G07", "high", f"Parts add to {off[0]:g}, not to the whole ({total:g})")


def check_confidence(add, xkey, keys, points):
    if not points:
        return
    first = points[0]
    column = next((k for k in first if "confidence" in k.lower() and k not in keys), None)
    if not column or any(first.get(k) for k in ("low_confidence", "uncertain", "flag")) or "confidence" in text(first.get(xkey, "")).lower():
        return
    value, scale = num(first[column]), [num(r.get(column)) for r in points]
    half = 0.5 if all(v <= 1 for v in scale if v is not None) else 50
    if str(first[column]).lower() == "low" or (value is not None and value < half):
        add("G16", "high", f"Ranking is headed by an unmarked low-confidence row ({column} {first[column]})")


def chart_blocks(doc):
    """[(index, block)] to lint; ValueError when the JSON is not a block, a list of blocks or a document."""
    blocks = doc
    if isinstance(doc, dict):
        blocks = doc["blocks"] if "blocks" in doc else [doc] if "kind" in doc or doc.get("type") in BLOCK_TYPES else None
    if not isinstance(blocks, list) or not all(isinstance(b, dict) for b in blocks):
        raise ValueError("not a block, a list of blocks or a document with `blocks`")
    typed = [{**b, "type": "chart"} if "type" not in b and "kind" in b else b for b in blocks]
    return [(i, b) for i, b in enumerate(typed) if b.get("type") in TYPES]


def lint(doc):
    """Findings for one block, a list of blocks or a document; ValueError when it cannot be read."""
    charts = {r["id"]: r for r in load_rows("chart")}
    findings = []
    for i, block in chart_blocks(doc):

        def add(rule, severity, message, i=i):
            f = {"block": i, "rule": rule, "severity": severity, "message": message}
            if f not in findings:
                findings.append(f)

        check_block(block, add, charts)
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reject charts that break the chart rules (charts.csv limits, G rules).")
    ap.add_argument("paths", nargs="+", help="JSON files holding a block, a list or a document; - for stdin")
    ap.add_argument("--json", action="store_true", help="Machine-readable output")
    ap.add_argument("--fail-on", choices=SEVERITY, default="medium", help="Lowest severity that makes the exit code 1 (default medium)")
    args = ap.parse_args(argv)
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    findings, linted = [], 0
    for path in args.paths:
        try:
            raw = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
            doc = json.loads(raw.lstrip("\ufeff"))
            findings += [{"file": path, **f} for f in lint(doc)]
            linted += len(chart_blocks(doc))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            print(f"Cannot read {path}: {e}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(f"{f['file']}:blocks[{f['block']}]  {f['severity']:<6} {f['rule']:<4} {f['message']}")
        counts = ", ".join(f"{sum(f['severity'] == s for f in findings)} {s}" for s in SEVERITY)
        print(f"{len(args.paths)} file(s), {linted} chart block(s) linted, {len(findings)} finding(s): {counts}")
    limit = SEVERITY.index(args.fail_on)
    return 1 if any(SEVERITY.index(f["severity"]) <= limit for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
