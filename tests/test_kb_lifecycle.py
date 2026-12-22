"""Tests for skills/knowledge-base/scripts/kb_lifecycle.py. Run: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/knowledge-base/scripts"))
import kb_lifecycle  # noqa: E402

RULE = """---
kind: rule
version: 1
status: {status}
source: case
evidence: [plot-library]
---
Use plotly for every chart.

**Evidence:** plot-library.
"""
CASE = {"prompt": "Chart revenue by month.", "pass_criteria": ["imports plotly"], "model": "m", "runs": 3}


class LifecycleTest(unittest.TestCase):
    def setUp(self):
        self.skill = Path(tempfile.mkdtemp()) / "demo"
        (self.skill / "knowledge-base/rules").mkdir(parents=True)
        (self.skill / "knowledge-base/evals").mkdir()
        (self.skill / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
        self.rule = self.skill / "knowledge-base/rules/plot.md"
        self.case = self.skill / "knowledge-base/evals/plot-library.json"
        self.case.write_text(json.dumps(CASE), encoding="utf-8")

    def status(self, s):
        self.rule.write_text(RULE.format(status=s), encoding="utf-8")

    def rec(self, arm, passed, day="2026-12-01"):
        return kb_lifecycle.record(self.case, arm, passed, 3, date.fromisoformat(day))

    def moves(self, write=False):
        return [(old, new) for _, old, new, _ in kb_lifecycle.propose([str(self.skill)], write=write)]

    def test_record_appends_and_validates(self):
        self.assertEqual(self.rec("with", 3), [])
        self.assertEqual(json.loads(self.case.read_text())["results"][0]["arm"], "with")

    def test_record_refuses_bad_result(self):
        self.assertTrue(self.rec("with", 4))
        self.assertNotIn("results", json.loads(self.case.read_text()))

    def test_needs_a_case_to_ready(self):
        self.status("needs-a-case")
        self.assertEqual(self.moves(), [("needs-a-case", "ready")])
        self.case.unlink()
        self.assertEqual(self.moves(), [])

    def test_ready_to_active_when_entry_helps(self):
        self.status("ready")
        self.rec("with", 3)
        self.assertEqual(self.moves(), [])  # no "without" run yet
        self.rec("without", 0)
        self.assertEqual(self.moves(), [("ready", "active")])

    def test_ready_stays_when_entry_does_not_help(self):
        self.status("ready")
        self.rec("with", 3)
        self.rec("without", 3)
        self.assertEqual(self.moves(), [])

    def test_active_to_demoted_when_upstream_caught_up(self):
        self.status("active")
        self.rec("with", 3)
        self.rec("without", 0)
        self.assertEqual(self.moves(), [])
        self.rec("without", 3, "2026-12-20")
        self.assertEqual(self.moves(), [("active", "demoted")])

    def test_active_failing_with_entry_is_flagged(self):
        self.status("active")
        self.rec("with", 1)
        self.rec("without", 0)
        self.assertEqual(self.moves(), [("active", "review")])

    def test_demoted_back_to_active_or_remove(self):
        self.status("demoted")
        self.rec("with", 3)
        self.rec("without", 3)
        self.assertEqual(self.moves(), [("demoted", "remove")])
        self.rec("without", 1, "2026-12-20")
        self.assertEqual(self.moves(), [("demoted", "active")])

    def test_newest_result_wins(self):
        self.status("active")
        self.rec("with", 3)
        self.rec("without", 3, "2026-11-01")
        self.rec("without", 0, "2026-12-01")
        self.assertEqual(self.moves(), [])

    def test_write_changes_status_only(self):
        self.status("ready")
        self.rec("with", 3)
        self.rec("without", 0)
        self.moves(write=True)
        self.assertEqual(self.rule.read_text(), RULE.format(status="active"))

    def test_write_never_removes(self):
        self.status("demoted")
        self.rec("with", 3)
        self.rec("without", 3)
        self.moves(write=True)
        self.assertTrue(self.rule.exists())
        self.assertIn("status: demoted", self.rule.read_text())

    def test_missing_or_broken_case_is_a_problem_not_a_traceback(self):
        self.assertIn("no such eval case", kb_lifecycle.record(self.case.with_name("nope.json"), "with", 1, 3)[0])
        self.case.write_text("{broken", encoding="utf-8")
        self.assertIn("not valid JSON", kb_lifecycle.record(self.case, "with", 1, 3)[0])
        self.status("active")
        (_, _, new, why), = kb_lifecycle.propose([str(self.skill)])
        self.assertEqual((new, "not valid JSON" in why), ("review", True))

    def test_unmigrated_entry_is_skipped(self):
        self.rule.write_text("---\nsource: case\n---\nUse plotly.\n\n**Evidence:** x.\n", encoding="utf-8")
        self.assertEqual(self.moves(), [])


if __name__ == "__main__":
    unittest.main()
