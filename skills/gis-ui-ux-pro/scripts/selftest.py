#!/usr/bin/env python3
"""Run every test and check of the skill with one command.

    python skills/gis-ui-ux-pro/scripts/selftest.py

Steps: unit tests (tests/), data validation (validate_data.py), palette
colour-vision consistency (map_lint.py --palettes), and the review-sample
regression (evals/check_review_sample.py, when the repo's evals/ is present).
Browser tests in tests/ skip when Playwright is missing or incomplete.

Exit code 0 when every step passes, 1 otherwise. Python 3 standard library only.
"""
import subprocess
import sys
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SKILL = SCRIPTS.parent
REPO = SKILL.parent.parent


def steps():
    py = sys.executable
    out = [
        ("unit tests", [py, "-m", "unittest", "discover", "-s", str(SCRIPTS / "tests")]),
        ("data validation", [py, str(SCRIPTS / "validate_data.py")]),
        ("palette colour vision", [py, str(SCRIPTS / "map_lint.py"), "--palettes", str(SKILL / "data" / "palettes.csv")]),
    ]
    regression = REPO / "evals" / "check_review_sample.py"
    if regression.exists():
        out.append(("review-sample regression", [py, str(regression)]))
    return out


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    results = []
    for name, cmd in steps():
        t = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(SCRIPTS))
        ok = r.returncode == 0
        results.append((name, ok, time.time() - t))
        print(f"== {name}: {'PASS' if ok else 'FAIL'} ({time.time() - t:.1f}s)")
        text = (r.stdout + r.stderr).strip()
        lines = text.splitlines()
        if not ok:
            print(text)
        elif name == "unit tests":
            print("   " + next((ln for ln in reversed(lines) if ln.startswith("Ran ")), "") +
                  ("  " + lines[-1] if lines and lines[-1] != "OK" else "  OK"))
        elif lines:
            print("   " + lines[-1])
    failed = [n for n, ok, _ in results if not ok]
    print(f"\n{'FAIL' if failed else 'PASS'}: {len(results) - len(failed)}/{len(results)} steps passed"
          + (f" (failed: {', '.join(failed)})" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
