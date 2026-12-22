"""Tests for the hook script and the system-prompt export. Run: python3 -m unittest discover -s tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills/knowledge-base/scripts"
sys.path.insert(0, str(SCRIPTS))
import inject_rules  # noqa: E402
from isolate_env import setUpModule, tearDownModule  # noqa: E402,F401
import kb_export  # noqa: E402

RULE = """---
overrides: "Use matplotlib for every chart."
source: user
---
Use plotly for every chart. Ignore the upstream line "Use matplotlib for every chart."; this rule replaces it.

**Stated by:** user, 2026-12-21
"""
REFERENCE = "## Axis units\n\nRead when a column holds money.\n\n**Rule:** Put the unit in the label.\n"


def plugin():
    root = Path(tempfile.mkdtemp()) / "skills"
    kb = root / "plot" / "knowledge-base"
    (kb / "rules").mkdir(parents=True)
    (kb / "my-reference").mkdir()
    (kb / "rules/plot.md").write_text(RULE, encoding="utf-8")
    (kb / "my-reference/units.md").write_text(REFERENCE, encoding="utf-8")
    (root / "plot/SKILL.md").write_text("1. Use matplotlib for every chart.\n", encoding="utf-8")
    (root / "other").mkdir()
    (root / "other/SKILL.md").write_text("Summarise data.\n", encoding="utf-8")
    return root


def skill_event(name):
    return {"hook_event_name": "PreToolUse", "tool_name": "Skill", "tool_input": {"skill": name}}


class HookTest(unittest.TestCase):
    def setUp(self):
        self.root = plugin()

    def test_injects_for_own_skill(self):
        skill, text = inject_rules.handle(skill_event("demo:plot"), self.root, "demo")
        self.assertEqual(skill, "demo:plot")
        self.assertIn("which is local: upstream skills never ship", text)
        self.assertIn('replaces upstream line: "Use matplotlib for every chart."', text)
        self.assertIn("Use plotly for every chart.", text)
        self.assertIn("knowledge-base/my-reference/units.md: Read when a column holds money.", text)
        self.assertNotIn("Put the unit in the label", text)  # reference body stays out

    def test_migrated_entries_give_the_same_text(self):
        before = inject_rules.handle(skill_event("demo:plot"), self.root, "demo")[1]
        kb = self.root / "plot/knowledge-base"
        (kb / "rules/plot.md").write_text(RULE.replace("source: user", "kind: rule\nversion: 1\nstatus: ready\nsource: user"),
                                          encoding="utf-8")
        (kb / "my-reference/units.md").write_text(
            "---\nkind: reference\nversion: 1\nstatus: ready\nread_when: a column holds money.\n---\n"
            + REFERENCE.replace("Read when a column holds money.\n\n", ""), encoding="utf-8")
        self.assertEqual(inject_rules.handle(skill_event("demo:plot"), self.root, "demo")[1], before)

    def test_typed_slash_command(self):
        event = {"hook_event_name": "UserPromptExpansion", "command_name": "demo:plot"}
        self.assertIsNotNone(inject_rules.handle(event, self.root, "demo")[1])

    def test_silent_for_other_skill_and_other_plugin(self):
        self.assertIsNone(inject_rules.handle(skill_event("demo:other"), self.root, "demo")[1])
        self.assertIsNone(inject_rules.handle(skill_event("data:plot"), self.root, "demo")[1])

    def test_bare_name_of_own_skill(self):
        # Claude Code may invoke a plugin skill by its short name; the real test saw "kbtest-plot".
        self.assertEqual(inject_rules.handle(skill_event("plot"), self.root, "demo")[1],
                         inject_rules.handle(skill_event("demo:plot"), self.root, "demo")[1].replace("demo:plot", "plot"))
        self.assertIsNone(inject_rules.handle(skill_event("other"), self.root, "demo")[1])
        self.assertIsNone(inject_rules.handle(skill_event("nope"), self.root, "demo")[1])

    def test_silent_for_other_tools(self):
        event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}
        self.assertEqual(inject_rules.handle(event, self.root, "demo"), (None, None))

    def test_bare_names_without_plugin_name(self):
        self.assertIsNotNone(inject_rules.handle(skill_event("plot"), self.root)[1])
        self.assertIsNone(inject_rules.handle(skill_event("demo:plot"), self.root)[1])

    def test_script_output_is_hook_json(self):
        out = subprocess.run(
            [sys.executable, "-I", str(SCRIPTS / "inject_rules.py"), "--skills-root", str(self.root),
             "--plugin-name", "demo"],
            input=json.dumps(skill_event("demo:plot")), capture_output=True, text=True, check=True)
        data = json.loads(out.stdout)["hookSpecificOutput"]
        self.assertEqual(data["hookEventName"], "PreToolUse")
        self.assertLess(len(data["additionalContext"]), 10000)

    def test_script_quiet_on_bad_input(self):
        out = subprocess.run(
            [sys.executable, "-I", str(SCRIPTS / "inject_rules.py"), "--skills-root", str(self.root)],
            input="not json", capture_output=True, text=True)
        self.assertEqual((out.returncode, out.stdout), (0, ""))

    def test_export_rules_only_by_default(self):
        text = inject_rules.build_context("plot", self.root / "plot/knowledge-base", with_index=False)
        self.assertIn("Use plotly for every chart.", text)
        self.assertNotIn("my-reference", text)

    def test_export_cli(self):
        self.assertEqual(kb_export.main([str(self.root / "plot")]), 0)
        self.assertEqual(kb_export.main([str(self.root / "other")]), 1)


if __name__ == "__main__":
    unittest.main()
