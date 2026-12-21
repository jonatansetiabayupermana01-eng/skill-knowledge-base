#!/usr/bin/env python3
"""Print a skill's knowledge-base rules as plain text for a runtime without hooks.

Chat bots and other harnesses that cannot run a Claude Code hook take this text in
their system prompt (or whatever plays that role). It is the same text the hook adds,
so every runtime reads one source: the skill's knowledge-base/ folder.

Usage: kb_export.py SKILL_DIR [--name NAME] [--with-index]
  --with-index  also list my-reference/ entries. Use it only for a runtime that can
                open those files; a bot that cannot read files gains nothing from it,
                and the index costs tokens on every message.
Exit code 1 when the skill has nothing to export.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inject_rules import build_context  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("skill_dir")
    ap.add_argument("--name", default="")
    ap.add_argument("--with-index", action="store_true")
    args = ap.parse_args(argv)
    skill_dir = Path(args.skill_dir)
    kb = skill_dir / "knowledge-base"
    name = args.name or skill_dir.resolve().name
    text = build_context(name, kb, with_index=args.with_index) if kb.is_dir() else None
    if not text:
        print(f"nothing to export: {name} has no knowledge-base rules", file=sys.stderr)
        return 1
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
