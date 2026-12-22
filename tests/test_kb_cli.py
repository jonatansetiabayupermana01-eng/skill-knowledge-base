"""Tests for skills/knowledge-base/scripts/kb.py. Run: python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/knowledge-base/scripts"))
import kb  # noqa: E402
from isolate_env import setUpModule, tearDownModule  # noqa: E402,F401
from inject_rules import build_context, parse_frontmatter  # noqa: E402

SKILL = "# Demo\n\n1. Use matplotlib for every chart.\n2. Search session logs on this machine.\n"
FLAT = """# Charts

Carried over from the fork.

## Use plotly

**Type:** CORRECTION
**Replaces:** SKILL.md > Steps

**Rule:** Use plotly for every chart.

**Reason:** Dashboards embed plotly only.

## Axis units

**Type:** example

**Rule:** Put the unit in the axis label.
"""
OLD_REF = "# Units\n\nRead when a column holds money.\n\n**Rule:** Put the unit in the label.\n"
OLD_RULE = '---\noverrides: "Use matplotlib for every chart."\nsource: user\n---\nUse plotly.\n\n**Stated by:** user, 2026-12-21\n'


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = kb.main(list(argv))
    return code, out.getvalue()


def skill_dir(files):
    d = Path(tempfile.mkdtemp()) / "demo"
    d.mkdir()
    (d / "SKILL.md").write_text(SKILL, encoding="utf-8")
    for rel, text in files.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text, encoding="utf-8")
    return d


class InitTest(unittest.TestCase):
    def test_init_adds_hook_and_folders_once(self):
        plugin = Path(tempfile.mkdtemp())
        (plugin / ".claude-plugin").mkdir()
        (plugin / ".claude-plugin/plugin.json").write_text('{"name": "demo"}', encoding="utf-8")
        (plugin / "skills/plot").mkdir(parents=True)
        (plugin / "skills/plot/SKILL.md").write_text(SKILL, encoding="utf-8")
        self.assertEqual(run("init", str(plugin), "--skill", "plot", "--skill", "missing")[0], 0)
        hooks = json.loads((plugin / "hooks/hooks.json").read_text(encoding="utf-8"))
        self.assertIn("--plugin-name demo", hooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"])
        self.assertTrue((plugin / "hooks/inject_rules.py").is_file())
        self.assertTrue((plugin / "hooks/kb_trust.py").is_file())
        self.assertTrue((plugin / "skills/plot/knowledge-base/rules").is_dir())
        self.assertFalse((plugin / "skills/missing").exists())
        code, out = run("init", str(plugin))
        self.assertEqual(code, 0)
        self.assertIn("keep", out)  # a second run changes nothing

    def test_init_does_not_overwrite_other_hooks(self):
        plugin = Path(tempfile.mkdtemp())
        (plugin / ".claude-plugin").mkdir()
        (plugin / ".claude-plugin/plugin.json").write_text('{"name": "demo"}', encoding="utf-8")
        (plugin / "hooks").mkdir()
        (plugin / "hooks/hooks.json").write_text('{"hooks": {}}', encoding="utf-8")
        self.assertIn("merge", run("init", str(plugin))[1])
        self.assertEqual((plugin / "hooks/hooks.json").read_text(encoding="utf-8"), '{"hooks": {}}')

    def test_init_needs_a_plugin(self):
        self.assertEqual(run("init", tempfile.mkdtemp())[0], 1)


class MigrateTest(unittest.TestCase):
    def test_dry_run_writes_nothing(self):
        d = skill_dir({"knowledge-base/charts.md": FLAT})
        code, out = run("migrate", str(d))
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertEqual([p.name for p in (d / "knowledge-base").iterdir()], ["charts.md"])

    def test_flat_file_splits_into_entries_with_todos(self):
        d = skill_dir({"knowledge-base/charts.md": FLAT})
        self.assertEqual(run("migrate", str(d / "knowledge-base"), "--write")[0], 1)  # TODOs left
        kbd = d / "knowledge-base"
        self.assertFalse((kbd / "charts.md").exists())
        meta, body = parse_frontmatter((kbd / "rules/use-plotly.md").read_text(encoding="utf-8"))
        self.assertEqual(meta["overrides"], ["TODO: exact line from SKILL.md > Steps"])
        self.assertTrue(body.startswith("## Use plotly"))
        self.assertIn("**Evidence:** none yet.", body)
        meta, _ = parse_frontmatter((kbd / "my-reference/axis-units.md").read_text(encoding="utf-8"))
        self.assertEqual(meta["read_when"], "TODO: situation")
        code, out = run("validate", str(d))
        self.assertEqual(code, 1)
        self.assertIn("todo:", out)
        # filling in the TODOs makes the entries pass
        for rel, old, new in (("rules/use-plotly.md", "TODO: exact line from SKILL.md > Steps",
                               "Use matplotlib for every chart."),
                              ("my-reference/axis-units.md", "TODO: situation", "a column holds money.")):
            p = kbd / rel
            p.write_text(p.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
        self.assertEqual(run("validate", str(d))[0], 0)

    def test_file_without_sections_is_one_entry(self):
        d = skill_dir({"knowledge-base/serving.md": "# Serving parity\n\nPair records by request ID.\n"})
        run("migrate", str(d), "--write")
        text = (d / "knowledge-base/my-reference/serving-parity.md").read_text(encoding="utf-8")
        self.assertIn("Pair records by request ID.", text)

    def test_old_two_folder_entries_get_fields_and_same_hook_text(self):
        d = skill_dir({"knowledge-base/rules/plot.md": OLD_RULE, "knowledge-base/my-reference/units.md": OLD_REF})
        before = build_context("demo", d / "knowledge-base")
        self.assertEqual(run("migrate", str(d), "--write")[0], 0)
        self.assertEqual(build_context("demo", d / "knowledge-base"), before)
        code, out = run("validate", str(d))
        self.assertEqual(code, 0)
        self.assertNotIn("warn", out)
        self.assertIn("nothing to migrate", run("migrate", str(d))[1])


class SyncTest(unittest.TestCase):
    def test_sync_keeps_knowledge_base_and_reports_stale(self):
        local = skill_dir({"knowledge-base/rules/plot.md": OLD_RULE, "references/old.md": "x\n"})
        up = skill_dir({"references/new.md": "y\n"})
        (up / "SKILL.md").write_text("# Demo\n\n1. Use seaborn for every chart.\n", encoding="utf-8")
        code, out = run("sync", str(up), str(local))
        self.assertEqual(code, 0)
        self.assertIn("add    references/new.md", out)
        self.assertIn("change SKILL.md", out)
        self.assertIn("remove references/old.md", out)
        self.assertTrue((local / "references/old.md").exists())  # dry run
        code, out = run("sync", str(up), str(local), "--write")
        self.assertEqual(code, 1)  # the rule's upstream line is gone
        self.assertIn("stale", out)
        self.assertFalse((local / "references/old.md").exists())
        self.assertEqual((local / "SKILL.md").read_text(encoding="utf-8"), (up / "SKILL.md").read_text(encoding="utf-8"))
        self.assertTrue((local / "knowledge-base/rules/plot.md").exists())


class ClashesTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for plugin in ("demo", "data", "other"):
            (self.root / plugin / ".claude-plugin").mkdir(parents=True)
            (self.root / plugin / ".claude-plugin/plugin.json").write_text(json.dumps({"name": plugin}))
            for skill in ("plot", f"{plugin}-only"):
                (self.root / plugin / "skills" / skill).mkdir(parents=True)
                (self.root / plugin / "skills" / skill / "SKILL.md").write_text(SKILL, encoding="utf-8")

    def test_same_name_without_knowledge_base_is_a_note(self):
        code, out = run("clashes", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("note  plot: data:plot, demo:plot, other:plot", out)
        self.assertNotIn("-only", out)

    def test_same_name_with_knowledge_base_fails_and_suggests_a_rename(self):
        (self.root / "demo/skills/plot/knowledge-base/rules").mkdir(parents=True)
        code, out = run("clashes", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("rules of demo:plot can reach the wrong skill", out)
        self.assertIn("demo:plot -> demo-plot; other:plot -> other-plot", out)

    def test_two_cached_versions_of_one_plugin_count_once(self):
        copy = self.root / "cache-copy"
        (copy / ".claude-plugin").mkdir(parents=True)
        (copy / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "demo"}))
        (copy / "skills/plot/knowledge-base").mkdir(parents=True)
        (copy / "skills/plot/SKILL.md").write_text(SKILL, encoding="utf-8")
        first_line = run("clashes", str(self.root))[1].splitlines()[0]
        self.assertEqual(first_line.split(". ")[0].count("demo:plot"), 1)


class PassThroughTest(unittest.TestCase):
    def test_export(self):
        d = skill_dir({"knowledge-base/rules/plot.md": OLD_RULE})
        code, out = run("export", str(d))
        self.assertEqual(code, 0)
        self.assertIn("Use plotly.", out)


if __name__ == "__main__":
    unittest.main()
