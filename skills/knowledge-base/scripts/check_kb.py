#!/usr/bin/env python3
"""Check knowledge-base files against the skill-knowledge-base guide (beta).

Usage: python3 check_kb.py PATH [PATH ...]
Each PATH is a knowledge-base .md file, a knowledge-base/ folder, or a skill
folder that contains one. Exit code 0 when every file passes, 1 otherwise.

Checks the rules a machine can check:
  header    no YAML header with name: or description:
  words     at most 300 words per file
  pointer   SKILL.md, or a patch in patches/, has a line pointing to the file
  wording   that pointer line does not say always / before answering / wins
  correction  a CORRECTION entry names the upstream file and heading it replaces,
            and both exist
Registry and evals checks live in the plugin repo, not here.
"""
import re
import sys
from pathlib import Path

MAX_WORDS = 300
BANNED = [
    r"\bselalu\b", r"sebelum menjawab", r"\balways\b", r"before answering",
    r"take precedence", r"\bmenang\b", r"\bwins?\b", r"follow them",
]
HEADER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


def collect(paths):
    files = []
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix == ".md":
            files.append(p)
        elif p.is_dir():
            kb = p if p.name == "knowledge-base" else p / "knowledge-base"
            files.extend(sorted(kb.rglob("*.md")))
    return files


def skill_md_for(kb_file):
    for parent in kb_file.parents:
        if parent.name == "knowledge-base":
            return parent.parent / "SKILL.md"
    return None


def headings(text):
    return {m.group(1).strip().lower() for m in re.finditer(r"^#+\s+(.+)$", text, re.M)}


def check_file(path):
    problems = []
    text = path.read_text(encoding="utf-8")

    m = HEADER_RE.match(text)
    if m and re.search(r"^(name|description)\s*:", m.group(1), re.M):
        problems.append("header: file has a name/description header, so it can be mistaken for a skill")

    words = len(text.split())
    if words > MAX_WORDS:
        problems.append(f"words: {words} words, limit {MAX_WORDS}; split it by topic")

    skill_md = skill_md_for(path)
    if skill_md is None or not skill_md.is_file():
        problems.append("pointer: no SKILL.md found beside the knowledge-base/ folder")
    else:
        rel = path.relative_to(skill_md.parent).as_posix()
        lines = [l for l in skill_md.read_text(encoding="utf-8").splitlines() if rel in l]
        patch_dir = skill_md.parent / "patches"
        if patch_dir.is_dir():
            for patch in sorted(patch_dir.glob("*.patch")):
                lines += [l[1:] for l in patch.read_text(encoding="utf-8").splitlines()
                          if l.startswith("+") and not l.startswith("+++") and rel in l]
        if not lines:
            problems.append(f"pointer: no line pointing to {rel} in SKILL.md or patches/*.patch")
        for line in lines:
            hits = [b for b in BANNED if re.search(b, line, re.I)]
            if hits:
                problems.append(f"wording: pointer line forces loading or priority ({', '.join(hits)}): {line.strip()[:120]}")

    if re.search(r"\bCORRECTION\b", text):
        target = re.search(r"\*\*Replaces:\*\*\s*(.+)", text)
        if not target:
            problems.append("correction: CORRECTION entry has no 'Replaces:' line")
        else:
            value = re.sub(r"<!--.*?-->", "", target.group(1)).strip()
            parts = [s.strip(" `") for s in value.split(">", 1)]
            if len(parts) != 2 or not all(parts):
                problems.append(f"correction: 'Replaces:' must read '<file> > <heading>', got: {value}")
            elif skill_md is not None:
                up = skill_md.parent / parts[0]
                if not up.is_file():
                    problems.append(f"correction: replaced file not found: {parts[0]}")
                elif parts[1].lower().lstrip("# ") not in headings(up.read_text(encoding="utf-8")):
                    problems.append(f"correction: heading not found in {parts[0]}: {parts[1]}")
    return problems


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    files = collect(argv)
    if not files:
        print("no knowledge-base .md files found")
        return 1
    failed = 0
    for f in files:
        problems = check_file(f)
        if problems:
            failed += 1
            print(f"FAIL {f}")
            for p in problems:
                print(f"  - {p}")
        else:
            print(f"ok   {f}")
    print(f"\n{len(files) - failed}/{len(files)} files pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
