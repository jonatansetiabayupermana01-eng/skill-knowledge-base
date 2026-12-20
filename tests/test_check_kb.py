"""Tests for skills/knowledge-base-entry/scripts/check_kb.py. Run: python3 -m unittest discover tests"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_kb", ROOT / "skills/knowledge-base-entry/scripts/check_kb.py")
check_kb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_kb)

SKILL = """---
name: demo
description: Demo skill.
---

# Demo

## Validation Loop

Average the batch means.

{pointer}
"""

GOOD = """## Bobot loss validasi

**Jenis:** KOREKSI
**Mengganti:** SKILL.md > Validation Loop

**Aturan:** Bobot tiap rata-rata batch dengan ukuran batch.

**Alasan:** Batch terakhir lebih kecil.

**Kasus pemicu:** Empat loss 1 dan satu loss 3.

**Bukti:** 1,4 bukan 2,0; evals/val-loss-partial-batch.
"""


class CheckKbTest(unittest.TestCase):
    def make(self, entry, pointer="Baca `knowledge-base/loss.md` saat menghitung loss validasi."):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "knowledge-base").mkdir()
        (tmp / "SKILL.md").write_text(SKILL.format(pointer=pointer), encoding="utf-8")
        f = tmp / "knowledge-base" / "loss.md"
        f.write_text(entry, encoding="utf-8")
        return f

    def test_good_entry_passes(self):
        self.assertEqual(check_kb.check_file(self.make(GOOD)), [])

    def test_header_fails(self):
        p = check_kb.check_file(self.make("---\nname: demo\ndescription: x\n---\n" + GOOD))
        self.assertTrue(any(x.startswith("header") for x in p))

    def test_too_long_fails(self):
        p = check_kb.check_file(self.make(GOOD + " kata" * 300))
        self.assertTrue(any(x.startswith("words") for x in p))

    def test_missing_pointer_fails(self):
        p = check_kb.check_file(self.make(GOOD, pointer=""))
        self.assertTrue(any(x.startswith("pointer") for x in p))

    def test_forcing_pointer_fails(self):
        for line in ["Selalu baca `knowledge-base/loss.md`.",
                     "Read [rules](knowledge-base/loss.md) before answering.",
                     "Baca `knowledge-base/loss.md` sebelum menjawab."]:
            p = check_kb.check_file(self.make(GOOD, pointer=line))
            self.assertTrue(any(x.startswith("wording") for x in p), line)

    def test_koreksi_without_target_fails(self):
        p = check_kb.check_file(self.make(GOOD.replace("**Mengganti:** SKILL.md > Validation Loop\n", "")))
        self.assertTrue(any(x.startswith("koreksi") for x in p))

    def test_koreksi_unknown_heading_fails(self):
        p = check_kb.check_file(self.make(GOOD.replace("Validation Loop", "Evaluation Loop")))
        self.assertTrue(any("heading not found" in x for x in p))

    def test_pointer_in_patch_passes(self):
        f = self.make(GOOD, pointer="")
        patches = f.parent.parent / "patches"
        patches.mkdir()
        (patches / "pointer.patch").write_text(
            "--- a/SKILL.md\n+++ b/SKILL.md\n@@ -1 +1,2 @@\n"
            "+Baca `knowledge-base/loss.md` saat menghitung loss validasi.\n", encoding="utf-8")
        self.assertEqual(check_kb.check_file(f), [])

    def test_forcing_pointer_in_patch_fails(self):
        f = self.make(GOOD, pointer="")
        patches = f.parent.parent / "patches"
        patches.mkdir()
        (patches / "pointer.patch").write_text(
            "+Selalu baca `knowledge-base/loss.md` sebelum menjawab.\n", encoding="utf-8")
        self.assertTrue(any(x.startswith("wording") for x in check_kb.check_file(f)))


if __name__ == "__main__":
    unittest.main()
