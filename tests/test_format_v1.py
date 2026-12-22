"""Entry format 1 stays readable. Run: python3 -m unittest discover -s tests

tests/fixtures/format-v1/ holds entries written in format 1, including the older
entries without kind: that format 1 still accepts. If a change makes this test fail,
it breaks existing knowledge bases: see docs/entry-format.md before changing the test.
"""
import contextlib
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/knowledge-base/scripts"))
import check_kb  # noqa: E402
from isolate_env import setUpModule, tearDownModule  # noqa: E402,F401
from inject_rules import build_context  # noqa: E402

DEMO = ROOT / "tests/fixtures/format-v1/demo"


class FormatV1Test(unittest.TestCase):
    def test_schema_says_format_1(self):
        self.assertIn("Entry format 1", check_kb.SCHEMA["$comment"])

    def test_format_1_entries_still_pass(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check_kb.main([str(DEMO)]), 0)

    def test_format_1_entries_still_reach_the_model(self):
        text = build_context("demo", DEMO / "knowledge-base")
        for piece in ('replaces upstream line: "Use matplotlib for every chart."', "Use plotly for every chart.",
                      "Label every axis with its unit.", "money.md: Read when a column holds money or percentages.",
                      "legacy-ref.md: Read when a column holds dates."):
            self.assertIn(piece, text)


if __name__ == "__main__":
    unittest.main()
