"""Tests for skills/knowledge-base/scripts/kb_registry.py. Run: python3 -m unittest discover -s tests"""
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/knowledge-base/scripts"))
import kb_registry  # noqa: E402

SKILL = "---\nname: demo\ndescription: Demo skill.\n---\n\n1. Use matplotlib for every chart.\n"
RULE = """---
kind: rule
version: 1
status: active
source: case
overrides: "Use matplotlib for every chart."
evidence: [plot-library]
verified: 2026-12-01
upstream_commit: abc1234
---
Use plotly for every chart. Ignore the upstream line "Use matplotlib for every chart."; this rule replaces it.

**Reason:** The dashboards only embed plotly figures.
**Evidence:** plot-library, failed 3/3 without the rule.
"""
CASE = {"prompt": "Chart revenue by month.", "pass_criteria": ["imports plotly"], "model": "m", "runs": 3}


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.skill = self.tmp / "demo"
        (self.skill / "knowledge-base/rules").mkdir(parents=True)
        (self.skill / "knowledge-base/evals").mkdir()
        (self.skill / "SKILL.md").write_text(SKILL, encoding="utf-8")
        self.rule = self.skill / "knowledge-base/rules/plot.md"
        self.rule.write_text(RULE, encoding="utf-8")
        self.case = self.skill / "knowledge-base/evals/plot-library.json"
        self.case.write_text(json.dumps(CASE), encoding="utf-8")
        self.reg = self.tmp / "registry.json"

    def build(self):
        return kb_registry.main(["build", str(self.skill), "--out", str(self.reg)])

    def check(self):
        records, problems = kb_registry.entries([str(self.skill)], self.tmp)
        old = json.loads(self.reg.read_text(encoding="utf-8"))["entries"]
        return kb_registry.compare(records, old) + [e for errs in problems.values() for e in errs]

    def test_build_then_check_passes(self):
        self.assertEqual(self.build(), 0)
        entry = json.loads(self.reg.read_text())["entries"][0]
        self.assertEqual((entry["path"], entry["version"], entry["status"]),
                         ("demo/knowledge-base/rules/plot.md", 1, "active"))
        self.assertIsNotNone(entry["evals"]["plot-library"])
        self.assertEqual(self.check(), [])
        self.assertEqual(kb_registry.main(["check", str(self.skill), "--registry", str(self.reg)]), 0)

    def test_content_change_without_version_fails(self):
        self.build()
        self.rule.write_text(RULE.replace("plotly figures", "plotly charts"), encoding="utf-8")
        self.assertTrue(any("raise it to 2" in p for p in self.check()))

    def test_content_change_with_version_needs_rebuild(self):
        self.build()
        self.rule.write_text(RULE.replace("plotly figures", "plotly charts").replace("version: 1", "version: 2"))
        self.assertTrue(any("out of date" in p for p in self.check()))
        self.build()
        self.assertEqual(self.check(), [])

    def test_state_change_needs_no_version(self):
        self.build()
        self.rule.write_text(RULE.replace("2026-12-01", "2026-12-20"), encoding="utf-8")
        problems = self.check()
        self.assertFalse(any("raise it" in p for p in problems))
        self.assertTrue(any("out of date" in p for p in problems))

    def test_version_jump_fails(self):
        self.build()
        self.rule.write_text(RULE.replace("version: 1", "version: 3").replace("figures", "charts"))
        self.assertTrue(any("by one" in p for p in self.check()))

    def test_new_and_removed_files_fail(self):
        self.build()
        self.rule.rename(self.rule.with_name("plotting.md"))
        problems = self.check()
        self.assertTrue(any("not in the registry" in p for p in problems))
        self.assertTrue(any("file is gone" in p for p in problems))

    def test_missing_registry_fails(self):
        self.assertEqual(kb_registry.main(["check", str(self.skill), "--registry", str(self.reg)]), 1)

    def test_changed_eval_case_needs_rebuild(self):
        self.build()
        self.case.write_text(json.dumps({**CASE, "runs": 5}), encoding="utf-8")
        self.assertTrue(any("out of date" in p for p in self.check()))

    def test_active_entry_needs_eval_case(self):
        self.case.unlink()
        self.build()
        self.assertTrue(any("needs evals/plot-library.json" in p for p in self.check()))

    def test_ready_entry_without_eval_case_passes(self):
        self.case.unlink()
        self.rule.write_text(RULE.replace("status: active", "status: ready"), encoding="utf-8")
        self.build()
        self.assertEqual(self.check(), [])

    def test_bad_eval_case_fails(self):
        self.case.write_text(json.dumps({**CASE, "runs": 0, "seed": 1}), encoding="utf-8")
        self.build()
        problems = self.check()
        self.assertTrue(any("runs: must be at least 1" in p for p in problems))
        self.assertTrue(any("seed: unknown field" in p for p in problems))

    def test_eval_results_validate(self):
        results = [{"date": "2026-12-01", "arm": "without", "passed": 0, "runs": 3, "upstream_commit": "abc1234"}]
        self.case.write_text(json.dumps({**CASE, "results": results}), encoding="utf-8")
        self.build()
        self.assertEqual(self.check(), [])
        results[0]["arm"] = "maybe"
        self.case.write_text(json.dumps({**CASE, "results": results}), encoding="utf-8")
        self.assertTrue(any("arm" in p for p in self.check()))

    def stale(self, **kw):
        records, _ = kb_registry.entries([str(self.skill)], self.tmp)
        out = kb_registry.stale(records, {r["path"]: self.tmp / r["path"] for r in records},
                                today=date(2026, 12, 22), **kw)
        return out.get("demo/knowledge-base/rules/plot.md", [])

    def test_fresh_entry_is_not_stale(self):
        self.assertEqual(self.stale(upstream_commit="abc1234def"), [])

    def test_stale_verify_old_date(self):
        self.assertTrue(any("21 days ago" in w for w in self.stale(max_age=7)))

    def test_stale_verify_new_upstream_commit(self):
        self.assertTrue(any("upstream is now 9999999" in w for w in self.stale(upstream_commit="9999999")))

    def test_never_verified(self):
        self.rule.write_text(RULE.replace("verified: 2026-12-01\n", ""), encoding="utf-8")
        self.assertTrue(any("never checked" in w for w in self.stale()))

    def test_stale_line(self):
        (self.skill / "SKILL.md").write_text(SKILL.replace("matplotlib", "seaborn"), encoding="utf-8")
        self.assertTrue(any(w.startswith("stale-line") for w in self.stale()))

    def test_demoted_is_obsolete(self):
        self.rule.write_text(RULE.replace("status: active", "status: demoted"), encoding="utf-8")
        self.assertTrue(any(w.startswith("obsolete") for w in self.stale()))


if __name__ == "__main__":
    unittest.main()
