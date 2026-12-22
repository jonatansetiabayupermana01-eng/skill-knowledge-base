"""Tests for skills/knowledge-base/scripts/check_kb.py. Run: python3 -m unittest discover -s tests"""
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/knowledge-base/scripts"
sys.path.insert(0, str(SCRIPTS))
spec = importlib.util.spec_from_file_location("check_kb", SCRIPTS / "check_kb.py")
check_kb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_kb)

SKILL = """---
name: demo
description: Demo skill.
---

# Demo

1. Use matplotlib for every chart.
2. Follow references/style.md.
"""

RULE = """---
overrides: "Use matplotlib for every chart."
source: case
---
Use plotly for every chart. Ignore the upstream line "Use matplotlib for every chart."; this rule replaces it.

**Reason:** The dashboards only embed plotly figures.
**Evidence:** evals/plot-library, failed 3/3 without the rule.
"""

REFERENCE = """## Axis units

Read when a column holds money or percentages.

**Type:** rule
**Rule:** Put the unit in the axis label, for example "Revenue (USD)".
**Reason:** Upstream says to label axes but not to show units.
**Trigger case:** A revenue chart labelled only "revenue".
**Evidence:** evals/axis-units.
"""


class CheckKbTest(unittest.TestCase):
    def skill(self, files):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "SKILL.md").write_text(SKILL, encoding="utf-8")
        (tmp / "references").mkdir()
        (tmp / "references/style.md").write_text("# Style\n\nUse colour #1f77b4.\n", encoding="utf-8")
        for rel, text in files.items():
            f = tmp / "knowledge-base" / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        return tmp

    def check(self, rel, text):
        tmp = self.skill({rel: text})
        return check_kb.check_file(tmp / "knowledge-base" / rel)

    def test_good_rule_passes(self):
        self.assertEqual(self.check("rules/plot.md", RULE), [])

    def test_good_reference_passes(self):
        self.assertEqual(self.check("my-reference/units.md", REFERENCE), [])

    def test_flat_file_fails_layout(self):
        self.assertIn("layout", self.check("units.md", REFERENCE)[0])

    def test_other_subfolder_fails_layout(self):
        self.assertIn("layout", self.check("knowledge/units.md", REFERENCE)[0])

    def test_rule_without_frontmatter_fails(self):
        problems = self.check("rules/plot.md", "Use plotly for every chart.\n")
        self.assertTrue(any("no frontmatter" in p for p in problems))

    def test_rule_bad_source_fails(self):
        problems = self.check("rules/plot.md", RULE.replace("source: case", "source: guess"))
        self.assertTrue(any("source must be" in p for p in problems))

    def test_case_rule_needs_evidence(self):
        text = RULE.replace("**Evidence:** evals/plot-library, failed 3/3 without the rule.\n", "")
        self.assertTrue(any("Evidence" in p for p in self.check("rules/plot.md", text)))

    def test_user_rule_needs_stated_by(self):
        text = RULE.replace("source: case", "source: user")
        self.assertTrue(any("Stated by" in p for p in self.check("rules/plot.md", text)))
        text = text.replace("**Evidence:** evals/plot-library, failed 3/3 without the rule.",
                            "**Stated by:** user, 2026-12-21")
        self.assertEqual(self.check("rules/plot.md", text), [])

    def test_stale_override_fails(self):
        text = RULE.replace('"Use matplotlib for every chart."', '"Use seaborn for every chart."', 1)
        self.assertTrue(any(p.startswith("stale") for p in self.check("rules/plot.md", text)))

    def test_override_of_companion_file_line_passes(self):
        text = RULE.replace('"Use matplotlib for every chart."', '"Use colour #1f77b4."', 1)
        self.assertEqual(self.check("rules/plot.md", text), [])

    def test_rule_without_override_passes(self):
        text = RULE.replace('overrides: "Use matplotlib for every chart."\n', "")
        self.assertEqual(self.check("rules/plot.md", text), [])

    def test_long_rule_fails_words(self):
        text = RULE + ("word " * 160)
        self.assertTrue(any(p.startswith("words") for p in self.check("rules/plot.md", text)))

    def test_long_reference_fails_words(self):
        text = REFERENCE + ("word " * 300)
        self.assertTrue(any(p.startswith("words") for p in self.check("my-reference/units.md", text)))

    def test_header_fails(self):
        text = "---\nname: units\ndescription: x\n---\n" + REFERENCE
        self.assertTrue(any(p.startswith("header") for p in self.check("my-reference/units.md", text)))

    def test_reference_without_read_when_fails(self):
        text = REFERENCE.replace("Read when a column holds money or percentages.\n", "")
        self.assertTrue(any(p.startswith("read-when") for p in self.check("my-reference/units.md", text)))

    def test_read_when_forcing_wording_fails(self):
        text = REFERENCE.replace("Read when a column holds money or percentages.",
                                 "Read when answering, always, before answering.")
        self.assertTrue(any("forces loading" in p for p in self.check("my-reference/units.md", text)))

    def test_correction_in_reference_is_misplaced(self):
        text = REFERENCE.replace("**Type:** rule", "**Type:** CORRECTION")
        self.assertTrue(any(p.startswith("misplaced") for p in self.check("my-reference/units.md", text)))

    def test_budget_over_cap_fails(self):
        files = {f"rules/r{i}.md": RULE.replace("Use plotly", "Use plotly " + "x" * 900) for i in range(12)}
        tmp = self.skill(files)
        self.assertTrue(check_kb.check_budget(tmp / "knowledge-base"))
        self.assertEqual(check_kb.check_budget(self.skill({"rules/plot.md": RULE}) / "knowledge-base"), [])

    def test_main_exit_codes(self):
        good = self.skill({"rules/plot.md": RULE, "my-reference/units.md": REFERENCE})
        self.assertEqual(check_kb.main([str(good)]), 0)
        bad = self.skill({"units.md": REFERENCE})
        self.assertEqual(check_kb.main([str(bad)]), 1)

RULE_V2 = """---
kind: rule
version: 1
status: active
source: case
overrides:
  - "Use matplotlib for every chart."
evidence: [evals/plot-library]
---
Use plotly for every chart.

**Reason:** The dashboards only embed plotly figures.
**Evidence:** evals/plot-library, failed 3/3 without the rule.
"""

REFERENCE_V2 = """---
kind: reference
version: 2
status: ready
read_when: a column holds money or percentages.
---
## Axis units

**Rule:** Put the unit in the axis label.
"""


class SchemaTest(unittest.TestCase):
    skill = CheckKbTest.skill
    check = CheckKbTest.check

    def warn(self, rel, text):
        tmp = self.skill({rel: text})
        warnings = []
        return check_kb.check_file(tmp / "knowledge-base" / rel, warnings), warnings

    def test_migrated_entries_pass_without_warning(self):
        self.assertEqual(self.warn("rules/plot.md", RULE_V2), ([], []))
        self.assertEqual(self.warn("my-reference/units.md", REFERENCE_V2), ([], []))

    def test_old_format_only_warns(self):
        problems, warnings = self.warn("rules/plot.md", RULE)
        self.assertEqual(problems, [])
        self.assertTrue(warnings and warnings[0].startswith("schema"))

    def bad(self, rel, text, expect):
        problems = self.check(rel, text)
        self.assertTrue(any(expect in p for p in problems), problems)

    def test_schema_failures(self):
        self.bad("rules/plot.md", RULE_V2.replace("source: case\n", ""), "source: required")
        self.bad("rules/plot.md", RULE_V2.replace("evidence: [evals/plot-library]\n", ""), "evidence: required")
        self.bad("rules/plot.md", RULE_V2.replace("status: active", "status: done"), "status: must be one of")
        self.bad("rules/plot.md", RULE_V2.replace("version: 1", "version: 0"), "version: must be at least 1")
        self.bad("rules/plot.md", RULE_V2.replace("version: 1", "version: one"), "version: must be integer")
        self.bad("rules/plot.md", RULE_V2.replace("kind: rule", "kind: rule\nowner: me"), "owner: unknown field")
        self.bad("rules/plot.md", RULE_V2.replace("kind: rule", "kind: reference"), "a file in rules/ is kind: rule")
        self.bad("my-reference/units.md", REFERENCE_V2.replace("read_when: a column holds money or percentages.\n", ""),
                 "read_when: required")
        self.bad("my-reference/units.md", REFERENCE_V2.replace("status: ready", "status: ready\nverified: 22-12-2026"),
                 "verified: does not match")

    def test_frontmatter_read_when_is_checked_for_forcing_words(self):
        text = REFERENCE_V2.replace("a column holds money", "always, before answering")
        self.bad("my-reference/units.md", text, "forces loading")

    def test_two_rules_overriding_one_line_conflict(self):
        tmp = self.skill({"rules/a.md": RULE_V2, "rules/b.md": RULE})
        self.assertTrue(check_kb.check_conflicts(tmp / "knowledge-base")[0].startswith("conflict"))
        self.assertEqual(check_kb.check_conflicts(self.skill({"rules/a.md": RULE_V2}) / "knowledge-base"), [])
        self.assertEqual(check_kb.main([str(tmp)]), 1)

    def test_validator_supports_every_schema_keyword(self):
        supported = {"$schema", "$id", "$comment", "title", "description", "type", "required", "additionalProperties",
                     "properties", "enum", "const", "minimum", "minLength", "pattern", "items", "minItems",
                     "allOf", "if", "then"}
        used = set()

        def walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    used.add(k)
                    walk(v.values() if k == "properties" else v)
            elif isinstance(node, (list, type({}.values()))):
                for v in node:
                    walk(v)
        walk(check_kb.SCHEMA)
        self.assertEqual(used - supported, set())


class FrontmatterTest(unittest.TestCase):
    def test_list_forms_and_int(self):
        meta, body = check_kb.parse_frontmatter(
            '---\nversion: 3\noverrides: "a"\noverrides: "b"\nevidence: [x, "y"]\n'
            'upstream_commit: 1234567\nread_when: z  # note\n---\nBody\n')
        self.assertEqual(meta, {"version": 3, "overrides": ["a", "b"], "evidence": ["x", "y"],
                                "upstream_commit": "1234567", "read_when": "z"})
        self.assertEqual(body, "Body")
        meta, _ = check_kb.parse_frontmatter('---\noverrides:\n  - "a: b"\n  - c\n---\n')
        self.assertEqual(meta, {"overrides": ["a: b", "c"]})
        self.assertEqual(check_kb.parse_frontmatter("No header\n"), ({}, "No header"))


if __name__ == "__main__":
    unittest.main()
