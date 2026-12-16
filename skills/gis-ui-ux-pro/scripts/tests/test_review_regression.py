"""evals/check_review_sample.py: the review sample keeps grading PASS, and the grader fails when it should."""
import importlib.util
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CHECK = REPO / "evals" / "check_review_sample.py"


def load():
    spec = importlib.util.spec_from_file_location("check_review_sample", CHECK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@unittest.skipUnless(CHECK.exists(), "evals/ not present (skill copied without the repo)")
class TestReviewRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load()
        key = (REPO / "evals" / "samples" / "ANSWER_KEY.md").read_text(encoding="utf-8")
        cls.planted, cls.incidental = cls.mod.parse_key(key)

    def test_key_parsed(self):
        self.assertEqual([r[2] for r in self.planted], ["C01", "I10", "I11", "S08", "T10"])
        self.assertIn((65, 67), self.incidental)
        self.assertIn((79, 79), self.incidental)

    def test_sample_passes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.mod.main([])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("PASS: 5/5", out.getvalue())

    def f(self, rule, line, severity="high"):
        return {"rule": rule, "line": line, "severity": severity, "message": "", "file": "x"}

    def all_found(self):
        return [self.f("C01", 41), self.f("I10", 63), self.f("I11", 66), self.f("S08", 55), self.f("T10", 71)]

    def test_missing_defect_fails(self):
        rows, extras = self.mod.grade(self.all_found()[:-1], self.planted, self.incidental)
        self.assertFalse(rows[-1][4])

    def test_wrong_line_fails(self):
        found = self.all_found()
        found[0] = self.f("C01", 12)
        rows, extras = self.mod.grade(found, self.planted, self.incidental)
        self.assertFalse(rows[0][4])
        self.assertEqual(len(extras), 1)

    def test_invented_defect_fails_but_low_and_incidental_pass(self):
        found = self.all_found() + [self.f("A04", 14, "medium")]
        self.assertEqual(len(self.mod.grade(found, self.planted, self.incidental)[1]), 1)
        found = self.all_found() + [self.f("S14", 48, "low"), self.f("B05", 79, "high")]
        self.assertEqual(self.mod.grade(found, self.planted, self.incidental)[1], [])


if __name__ == "__main__":
    unittest.main()
