#!/usr/bin/env python3
"""Profile a result table before designing its charts: what each column holds and
which questions (data/charts.csv intents) the table can answer.

    python data_profile.py table.csv|table.json|- [--json]

Input: CSV, or JSON as a list of objects, {columns, rows} or {rows: [...]}.

Python 3 standard library only. Exit codes: 0 profiled, 2 unreadable input.
"""
import argparse
import csv
import io
import json
import math
import re
import statistics
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from core import load_rows

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
ID_NAME = re.compile(r"(^|_)(id|uuid|guid|fid|objectid|osmid)$|(?-i:[a-z]I[Dd]$)", re.I)
YEAR_NAME = re.compile(r"(^|_)year$", re.I)
GEO_NAMES = {"lon": (re.compile(r"(^|_)(lon|lng|longitude)$", re.I), 180), "lat": (re.compile(r"(^|_)(lat|latitude)$", re.I), 90)}
DIRECTION_NAME = re.compile(r"(^|_)(bearing|direction|heading|azimuth)(_|$)|^wind_dir", re.I)
CSV_NULLS = {"", "null", "none", "nan", "na", "n/a"}
ORDERED = {"integer", "number", "date", "datetime", "year", "lon", "lat"}


def csv_value(s):
    s = (s or "").strip()
    if s.lower() in CSV_NULLS:
        return None
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    if re.match(r"-?0\d", s):  # codes such as 007 are not numbers
        return s
    for cast in (int, float):
        try:
            return cast(s)
        except ValueError:
            pass
    return s


def parse(text, suffix=""):
    """(column names, row dicts) from CSV or JSON text; ValueError when it is not a table."""
    if suffix != ".csv" and (suffix == ".json" or text.lstrip()[:1] in ("[", "{")):
        data = json.loads(text)
        columns, rows = [], data
        if isinstance(data, dict):
            declared = data.get("columns") or []
            if not isinstance(declared, list):
                raise ValueError("`columns` must be a list")
            columns = [str(c["key"] if isinstance(c, dict) else c) for c in declared]
            rows = data.get("rows")
        if not isinstance(rows, list):
            raise ValueError("expected a list of objects, {columns, rows} or {rows: [...]}")
        if columns:
            rows = [dict(zip(columns, r)) if isinstance(r, list) else r for r in rows]
        if not all(isinstance(r, dict) for r in rows):
            raise ValueError("every row must be an object, or a list under a `columns` header")
    else:
        reader = csv.reader(io.StringIO(text))
        columns = next(reader, [])
        rows = [dict(zip(columns, map(csv_value, r))) for r in reader if r]
    return list(dict.fromkeys(columns + [k for r in rows for k in r])), rows


def read(path):
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8-sig")
    return parse(text.lstrip("\ufeff"), Path(path).suffix.lower())


def kind_of(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, (dict, list)):
        return "nested"
    if DATE_RE.match(v):
        try:
            date.fromisoformat(v[:10])
            return "date" if len(v) == 10 else "datetime"
        except ValueError:
            pass
    return "string"


def column(name, raw):
    values = [v for v in raw if v is not None and v != "" and not (isinstance(v, float) and math.isnan(v))]
    kinds = Counter(map(kind_of, values))
    if not kinds:
        kind = "empty"
    elif set(kinds) <= {"integer", "number"}:
        kind = "number" if "number" in kinds else "integer"
    elif set(kinds) <= {"date", "datetime"}:
        kind = "datetime" if "datetime" in kinds else "date"
    else:
        kind = next(iter(kinds)) if len(kinds) == 1 else "mixed"
    for geo, (pattern, bound) in GEO_NAMES.items():
        if kind in ("integer", "number") and pattern.search(name) and all(abs(v) <= bound for v in values):
            kind = geo
    if kind == "integer" and YEAR_NAME.search(name) and all(1900 <= v <= 2100 for v in values):
        kind = "year"
    if kind in ("string", "integer") and (ID_NAME.search(name) or all(UUID_RE.match(str(v)) for v in values)):
        kind = "id"
    distinct = len({json.dumps(v, sort_keys=True) for v in values})
    col = {"name": name, "type": kind, "count": len(values),
           "null_pct": round(100 * (len(raw) - len(values)) / len(raw), 1) if raw else 0.0,
           "distinct": distinct, "min": None, "max": None, "notes": []}
    if kind in ORDERED:
        col["min"], col["max"] = min(values), max(values)
    if kind == "year":
        col["days"] = distinct  # distinct periods, like dates
    if raw and not values:
        col["notes"].append("all null")
    if kind == "mixed":
        col["notes"].append("mixed types: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
    if distinct == 1 and len(values) > 1:
        col["notes"].append("constant")
    if kind == "nested":
        col["notes"].append("nested values")
    if kind in ("date", "datetime"):
        days = sorted({date.fromisoformat(v[:10]) for v in values})
        col["days"] = len(days)
        steps = [(b - a).days for a, b in zip(days, days[1:])]
        typical = statistics.median(steps) if steps else 0
        col["notes"] += [f"gap {a}..{b} ({(b - a).days} days)" for a, b in zip(days, days[1:]) if (b - a).days > 1.5 * typical]
    return col


def suggest(columns, rows):
    charts = {r["id"]: r for r in load_rows("chart")}
    out = []

    def least(chart):
        return int(charts[chart]["min_points"] or 1)

    def add(chart, cols, note=""):
        out.append({"intent": charts[chart]["intent"], "chart": chart, "columns": cols, "note": note})

    def of(*types):
        return [c for c in columns if c["type"] in types and c["distinct"]]

    measures = [c for c in of("integer", "number") if c["distinct"] > 1 or len(rows) == 1]
    names = [c["name"] for c in measures]
    if measures:
        for d in of("date", "datetime", "year"):
            if d["days"] >= least("line"):
                add("line", [d["name"], *names], "a level or rate over time")
                add("column-period", [d["name"], *names], "amounts counted per period")
            else:
                add("stat-compare", [d["name"], *names], f"only {d['days']} date(s): no trend")
        for c in of("string", "bool"):
            if c["distinct"] < 2:
                continue
            add("ranked-bar" if c["distinct"] >= least("ranked-bar") else "stat-compare", [c["name"], *names])
            if c["distinct"] <= int(charts["share-bar"]["max_parts"]):
                add("share-bar", [c["name"], *names], "only if the values add to one total")
    for m in measures:
        add("histogram" if m["count"] >= least("histogram") else "value-list", [m["name"]])
    if len(measures) >= 2 and len(rows) >= least("scatter"):
        add("scatter", names)
    for c in columns:
        if c["count"] and DIRECTION_NAME.search(c["name"]):
            add("wind-rose", [c["name"]])
    geo = of("lon") + of("lat")
    if {c["type"] for c in geo} == {"lon", "lat"}:
        add("symbol-map", [c["name"] for c in geo])
    filled = [c["name"] for c in columns if c["count"]]
    if len(filled) >= 2:
        add("table", filled)
    return out


def profile(names, rows):
    columns = [column(n, [r.get(n) for r in rows]) for n in names]
    return {"rows": len(rows), "columns": columns, "suggestions": suggest(columns, rows)}


def render(report):
    def cell(v):
        s = "" if v is None else f"{v:g}" if isinstance(v, float) else str(v)
        return s if len(s) <= 32 else s[:29] + "..."

    table = [["column", "type", "null%", "distinct", "min", "max", "notes"]]
    table += [[cell(c["name"]), c["type"], cell(c["null_pct"]), cell(c["distinct"]), cell(c["min"]), cell(c["max"]),
               "; ".join(c["notes"])] for c in report["columns"]]
    widths = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
    out = [f"{report['rows']} rows, {len(report['columns'])} columns"]
    out += ["  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip() for r in table]
    out.append("\nQuestions this table can answer (chart ids from charts.csv):" if report["suggestions"] else "\nNothing to chart.")
    out += [f"  {s['intent']:<13}{s['chart']:<15}{', '.join(s['columns'])}" + (f"  ({s['note']})" if s["note"] else "")
            for s in report["suggestions"]]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Profile a JSON or CSV table and suggest the questions it can answer.")
    ap.add_argument("path", help="A .csv or .json file, or - for stdin")
    ap.add_argument("--json", action="store_true", help="Machine-readable output")
    args = ap.parse_args(argv)
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        report = profile(*read(args.path))
    except (OSError, ValueError, KeyError, csv.Error) as e:
        print(f"Cannot read {args.path}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
