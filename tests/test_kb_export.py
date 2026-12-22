"""Tests for the export formats of kb_export.py. Run: python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills/knowledge-base/scripts"))
import kb_export  # noqa: E402
from inject_rules import build_context  # noqa: E402

RULE = ('---\nkind: rule\nversion: 2\nstatus: active\nsource: case\noverrides:\n  - "Use matplotlib for every chart."\n'
        'evidence: [evals/plot]\n---\nUse plotly for every chart.\n\n**Evidence:** evals/plot, failed 3/3.\n')
RULE2 = '---\nsource: user\n---\nLabel every axis with its unit.\n\n**Stated by:** user, 2026-12-22\n'
REF = '---\nkind: reference\nversion: 1\nstatus: ready\nread_when: a column holds money.\n---\n## Units\n\nBody.\n'


def skill(name, files):
    d = Path(tempfile.mkdtemp()) / name
    for rel, text in files.items():
        (d / "knowledge-base" / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / "knowledge-base" / rel).write_text(text, encoding="utf-8")
    d.mkdir(exist_ok=True)
    (d / "SKILL.md").write_text("1. Use matplotlib for every chart.\n", encoding="utf-8")
    return d


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = kb_export.main([str(a) for a in argv])
    return code, out.getvalue() + err.getvalue()


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.plot = skill("plot", {"rules/plotly.md": RULE, "rules/units.md": RULE2, "my-reference/money.md": REF})
        self.other = skill("other", {"rules/units.md": RULE2})

    def test_every_format_carries_every_rule(self):
        bodies = ["Use plotly for every chart.", "Label every axis with its unit."]
        for fmt in kb_export.FORMATS:
            text = kb_export.render([self.plot], fmt)
            for body in bodies:
                self.assertIn(body if fmt != "json" else json.dumps(body)[1:-1], text, fmt)
            self.assertIn("Use matplotlib for every chart.", text, fmt)

    def test_text_is_the_hook_text(self):
        hook = build_context("plot", self.plot / "knowledge-base", with_index=True)
        self.assertEqual(kb_export.render([self.plot], "text", with_index=True), hook + "\n")

    def test_json_fields(self):
        data = json.loads(kb_export.render([self.plot, self.other], "json"))
        self.assertEqual([s["skill"] for s in data["skills"]], ["plot", "other"])
        rule = data["skills"][0]["rules"][0]
        self.assertEqual(rule["overrides"], ["Use matplotlib for every chart."])
        self.assertEqual((rule["version"], rule["status"], rule["source"]), (2, "active", "case"))
        self.assertNotIn("kind:", rule["text"])  # frontmatter stays out of the rule text
        self.assertEqual(data["skills"][0]["references"][0]["read_when"], "Read when a column holds money.")

    def test_agents_md(self):
        text = kb_export.render([self.plot], "agents-md")
        self.assertTrue(text.startswith("## Local rules for skill plot"))
        self.assertIn('### plotly.md\nReplaces upstream line: "Use matplotlib for every chart."', text)
        self.assertNotIn("money.md", text)
        self.assertIn("money.md: Read when a column holds money.", kb_export.render([self.plot], "agents-md", with_index=True))

    def test_nothing_to_export(self):
        empty = skill("empty", {})
        for fmt in kb_export.FORMATS:
            self.assertIsNone(kb_export.render([empty], fmt))
        self.assertEqual(run(empty)[0], 1)

    def test_out_and_check(self):
        out = Path(tempfile.mkdtemp()) / "AGENTS.md"
        self.assertEqual(run(self.plot, "--format", "agents-md", "--out", out)[0], 0)
        self.assertEqual(run(self.plot, "--format", "agents-md", "--check", out)[0], 0)
        rule = self.plot / "knowledge-base/rules/units.md"
        rule.write_text(RULE2.replace("its unit", "its unit and scale"), encoding="utf-8")
        code, msg = run(self.plot, "--format", "agents-md", "--check", out)
        self.assertEqual(code, 1)
        self.assertIn("stale export", msg)
        self.assertEqual(run(self.plot, "--check", Path(tempfile.mkdtemp()) / "missing.md")[0], 1)


if __name__ == "__main__":
    unittest.main()
