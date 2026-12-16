#!/usr/bin/env python3
"""Regression test: run map_lint.py on samples/review-sample.html and grade it
with samples/ANSWER_KEY.md, the same key the manual subagent eval uses.

PASS needs every planted defect found with its rule id on a line inside the
key's range, and no high or medium finding outside the planted rows and the
"known incidental bugs" lines (low findings are remarks and are allowed, as
the key says). Prints one line per planted defect and exits 1 on any FAIL.

Python 3 standard library only.
"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "samples"
SCRIPTS = HERE.parent / "skills" / "gis-ui-ux-pro" / "scripts"


def parse_range(s):
    """'41' -> (41, 41); '54-55' -> (54, 55)."""
    a, _, b = s.strip().partition("-")
    return int(a), int(b or a)


def parse_key(text):
    """Planted rows [(n, (lo, hi), rule, defect)] and incidental line ranges [(lo, hi)]."""
    planted, incidental = [], []
    for m in re.finditer(r"^\|\s*(\d+)\s*\|\s*([\d\s-]+?)\s*\|\s*(.+?)\s*\|\s*([A-Z]\d{2})\s*\|\s*$", text, re.M):
        planted.append((int(m.group(1)), parse_range(m.group(2)), m.group(4), m.group(3)))
    section = text.split("Known incidental bugs", 1)
    if len(section) == 2:
        block = section[1].split("\n\n", 2)
        for m in re.finditer(r"Lines?\s+(\d+(?:-\d+)?)", "\n".join(block[:2])):
            incidental.append(parse_range(m.group(1)))
    return planted, incidental


def grade(findings, planted, incidental):
    """(rows, extras): rows = [(n, rule, lines, defect, ok, found_line)], extras = unexpected high/medium findings."""
    rows, used = [], set()
    for n, (lo, hi), rule, defect in planted:
        hit = next((i for i, f in enumerate(findings) if f["rule"] == rule and lo <= f["line"] <= hi), None)
        if hit is not None:
            used.add(hit)
        rows.append((n, rule, f"{lo}" if lo == hi else f"{lo}-{hi}", defect, hit is not None,
                     findings[hit]["line"] if hit is not None else None))
    extras = [f for i, f in enumerate(findings)
              if i not in used and f["severity"] in ("high", "medium")
              and not any(lo <= f["line"] <= hi for lo, hi in incidental)
              and not any(f["rule"] == rule and lo <= f["line"] <= hi for _, (lo, hi), rule, _ in planted)]
    return rows, extras


def main(argv=None):
    ap = argparse.ArgumentParser(description="Grade map_lint.py against the review-sample answer key.")
    ap.add_argument("--sample", default=str(SAMPLES / "review-sample.html"))
    ap.add_argument("--key", default=str(SAMPLES / "ANSWER_KEY.md"))
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.path.insert(0, str(SCRIPTS))
    import map_lint

    try:
        planted, incidental = parse_key(Path(args.key).read_text(encoding="utf-8"))
        findings = map_lint.lint_paths([Path(args.sample)])
    except OSError as e:
        print(f"FAIL cannot read {e}")
        return 2
    if not planted:
        print(f"FAIL no planted rows parsed from {args.key}")
        return 1
    rows, extras = grade(findings, planted, incidental)
    for n, rule, lines, defect, ok, line in rows:
        where = f"found at line {line}" if ok else "not found"
        print(f"{'PASS' if ok else 'FAIL'}  #{n} {rule:<4} lines {lines:<6} {where}  - {defect[:60]}")
    for f in extras:
        print(f"FAIL  extra {f['severity']} {f['rule']} at line {f['line']}: {f['message']}")
    for f in findings:
        if f["severity"] == "low":
            print(f"note  low {f['rule']} at line {f['line']}: {f['message']}")
    found = sum(r[4] for r in rows)
    ok = found == len(rows) and not extras
    print(f"{'PASS' if ok else 'FAIL'}: {found}/{len(rows)} planted defects found, {len(extras)} unexpected high/medium finding(s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
