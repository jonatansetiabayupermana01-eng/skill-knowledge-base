#!/usr/bin/env python3
"""One command for a skill's knowledge base.

  kb.py init PLUGIN_DIR [--skill NAME ...]   add the rules hook to a plugin and empty
                                             knowledge-base/ folders to the named skills
  kb.py migrate KB_DIR [--write]             move a flat knowledge-base/ into rules/ and
                                             my-reference/, and add schema fields to old entries
  kb.py validate PATH [PATH ...]             check_kb.py
  kb.py export SKILL_DIR ... [--format text|json|agents-md] [--with-index] [--out F | --check F]
                                             kb_export.py: the rules for a bot or another agent
  kb.py sync UPSTREAM_SKILL LOCAL_SKILL [--write]
                                             copy a new upstream version over the local skill,
                                             keeping knowledge-base/, then report stale rules
  kb.py clashes [PATH ...]                   find skills with the same short name in two plugins
                                             (default: the installed plugins in ~/.claude/plugins)

migrate and sync only print what they would do unless --write is given.
Stdlib only. Exit code 0 on success, 1 when something needs fixing.
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_kb  # noqa: E402
import kb_export  # noqa: E402
from inject_rules import parse_frontmatter  # noqa: E402

TEMPLATE = HERE.parents[2] / "templates" / "hooks.json"
KB = "knowledge-base"
ORDER = ("kind", "version", "status", "source", "overrides", "read_when", "evidence",
         "verified", "upstream_commit")
TODO = "TODO"


def dump_frontmatter(meta, comments=()):
    lines = ["---"]
    for key in sorted(meta, key=lambda k: ORDER.index(k) if k in ORDER else len(ORDER)):
        value = meta[key]
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines += [f'  - "{v}"' for v in value]
        elif isinstance(value, int):
            lines.append(f"{key}: {value}")
        else:
            lines.append(f'{key}: "{value}"' if re.search(r"[:#\[\]]", value) else f"{key}: {value}")
    lines += [f"# {c}" for c in comments]
    return "\n".join(lines + ["---", ""])


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "entry"


# --- init -------------------------------------------------------------------

def cmd_init(args):
    plugin = Path(args.plugin_dir)
    manifest = plugin / ".claude-plugin" / "plugin.json"
    if not manifest.is_file():
        print(f"no {manifest}; PLUGIN_DIR must be a Claude Code plugin")
        return 1
    name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
    hooks = plugin / "hooks"
    hooks.mkdir(exist_ok=True)
    script = hooks / "inject_rules.py"
    if script.exists():
        print(f"keep   {script}")
    else:
        shutil.copy2(HERE / "inject_rules.py", script)
        print(f"create {script}")
    trust = hooks / "kb_trust.py"  # the hook imports it when a trust file is set up
    if trust.exists():
        print(f"keep   {trust}")
    else:
        shutil.copy2(HERE / "kb_trust.py", trust)
        print(f"create {trust}")
    config = hooks / "hooks.json"
    if not config.exists():
        config.write_text(TEMPLATE.read_text(encoding="utf-8").replace("PLUGIN_NAME", name), encoding="utf-8")
        print(f"create {config}")
    elif "inject_rules.py" in config.read_text(encoding="utf-8"):
        print(f"keep   {config}")
    else:
        print(f"merge  {config}: it has other hooks; add the two entries from {TEMPLATE} by hand")
    for skill in args.skill:
        skill_dir = plugin / "skills" / skill
        if not (skill_dir / "SKILL.md").is_file():
            print(f"skip   {skill_dir}: no SKILL.md")
            continue
        for folder in ("rules", "my-reference"):
            d = skill_dir / KB / folder
            d.mkdir(parents=True, exist_ok=True)
            (d / ".gitkeep").touch()
        print(f"create {skill_dir / KB}/rules/ and my-reference/")
    return 0


# --- migrate ----------------------------------------------------------------

def split_sections(text, stem):
    """Old flat files hold several entries, each under a '## ' heading. A file without
    one is a single entry titled by its '# ' heading or its file name."""
    parts = re.split(r"^## +", text, flags=re.M)
    if len(parts) > 1:
        return [(p.splitlines()[0].strip(), "\n".join(p.splitlines()[1:]).strip()) for p in parts[1:]]
    m = re.match(r"\s*# +(.+)\n", text)
    return [(m.group(1).strip(), text[m.end():].strip())] if m else [(stem.replace("-", " "), text.strip())]


def field(body, name):
    m = re.search(rf"^\*\*{name}:\*\*\s*(.+)$", body, re.M)
    return m.group(1).strip() if m else ""


def flat_entry(title, body):
    """(folder, file name, new text, notes) for one entry of an old flat file."""
    correction = field(body, "Type").upper() == "CORRECTION"
    body = re.sub(r"^\*\*Type:\*\*.*\n+", "", body, flags=re.M)
    replaces = field(body, "Replaces")
    body = re.sub(r"^\*\*Replaces:\*\*.*\n+", "", body, flags=re.M)
    if correction:
        meta = {"kind": "rule", "version": 1, "status": "needs-a-case", "source": "case",
                "overrides": [f"{TODO}: exact line from {replaces or 'upstream'}"]}
        if "**Evidence:**" not in body:
            body += "\n**Evidence:** none yet."
        text = dump_frontmatter(meta) + f"## {title}\n\n" + body.strip() + "\n"
        return "rules", text, [f"copy the exact upstream line ({replaces or 'section unknown'}) into overrides:"]
    meta = {"kind": "reference", "version": 1, "status": "needs-a-case", "read_when": f"{TODO}: situation"}
    text = dump_frontmatter(meta) + f"## {title}\n\n" + body.strip() + "\n"
    return "my-reference", text, ["write read_when: the narrow situation in which to open it"]


def add_schema_fields(path, folder):
    """New text for a two-folder entry written before the schema, or None if it has kind:."""
    text = path.read_text(encoding="utf-8")
    meta, body = parse_frontmatter(text)
    if "kind" in meta:
        return None
    new = {"kind": "rule" if folder == "rules" else "reference", "version": 1, "status": "needs-a-case"}
    new.update(meta)
    if folder == "my-reference" and "read_when" not in new:
        lines = body.splitlines()
        hit = next((i for i, l in enumerate(lines) if l.strip().lower().startswith("read when")), None)
        if hit is not None:
            new["read_when"] = re.sub(r"(?i)^read when\s*", "", lines.pop(hit).strip())
            body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return dump_frontmatter(new) + body + "\n"


def cmd_migrate(args):
    kb = Path(args.kb_dir)
    if kb.name != KB:
        kb = kb / KB
    if not kb.is_dir():
        print(f"no {kb}")
        return 1
    writes, removes, todo = {}, [], 0
    for path in sorted(kb.glob("*.md")):
        removes.append(path)
        for title, body in split_sections(path.read_text(encoding="utf-8"), path.stem):
            folder, text, notes = flat_entry(title, body)
            target = kb / folder / f"{slug(title)}.md"
            while target in writes or target.exists():
                target = target.with_name(target.stem + "-2.md")
            writes[target] = text
            todo += len(notes)
            print(f"move   {path.name} > {folder}/{target.name}" + "".join(f"\n         TODO {n}" for n in notes))
    for folder in ("rules", "my-reference"):
        for path in sorted((kb / folder).glob("*.md")) if (kb / folder).is_dir() else []:
            text = add_schema_fields(path, folder)
            if text:
                writes[path] = text
                print(f"fields {folder}/{path.name}: add kind, version, status")
    if not writes:
        print("nothing to migrate")
        return 0
    if not args.write:
        print(f"\ndry run: {len(writes)} files would be written, {len(removes)} removed. Add --write.")
        return 0
    for path, text in writes.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for path in removes:
        path.unlink()
    print(f"\nwrote {len(writes)} files, removed {len(removes)}; {todo} TODO lines to fill in, then run validate")
    return 1 if todo else 0


# --- sync -------------------------------------------------------------------

def upstream_files(skill_dir):
    return {p.relative_to(skill_dir) for p in skill_dir.rglob("*")
            if p.is_file() and KB not in p.relative_to(skill_dir).parts}


def cmd_sync(args):
    up, local = Path(args.upstream_skill), Path(args.local_skill)
    for d in (up, local):
        if not (d / "SKILL.md").is_file():
            print(f"no SKILL.md in {d}")
            return 1
    new, old = upstream_files(up), upstream_files(local)
    changes = [("add", p) for p in sorted(new - old)]
    changes += [("change", p) for p in sorted(new & old) if (up / p).read_bytes() != (local / p).read_bytes()]
    changes += [("remove", p) for p in sorted(old - new)]
    for action, p in changes:
        print(f"{action:<7}{p}")
    if not changes:
        print("upstream unchanged")
    if not args.write:
        if changes:
            print(f"\ndry run: {len(changes)} upstream files would change; knowledge-base/ is never touched. Add --write.")
        return 0
    for action, p in changes:
        if action == "remove":
            (local / p).unlink()
        else:
            (local / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(up / p, local / p)
    if not (local / KB).is_dir():
        return 0
    print("\nknowledge-base against the new upstream:")
    return check_kb.main([str(local)])


INSTALLED = "~/.claude/plugins/cache"


def plugins_under(paths):
    """{plugin name: root} for every .claude-plugin/plugin.json under the paths; first one wins,
    so an installed plugin cached in two versions counts once."""
    found = {}
    for path in paths:
        for manifest in sorted(Path(path).expanduser().rglob(".claude-plugin/plugin.json")):
            try:
                name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            found.setdefault(name, manifest.parent.parent)
    return found


def cmd_clashes(args):
    """Skills of the same short name in two plugins. The hook serves a short-name call in every
    plugin that has the name, so a knowledge base there can reach the wrong skill."""
    by_skill = {}
    for plugin, root in plugins_under(args.paths or [INSTALLED]).items():
        for skill in sorted((root / "skills").glob("*/SKILL.md")):
            by_skill.setdefault(skill.parent.name, []).append((plugin, skill.parent))
    clashes = 0
    for short, owners in sorted(by_skill.items()):
        if len(owners) < 2:
            continue
        full = ", ".join(f"{plugin}:{short}" for plugin, _ in owners)
        with_kb = [plugin for plugin, d in owners if (d / KB).is_dir()]
        if not with_kb:
            print(f"note  {short}: {full}; none has a knowledge base, so no rule can go astray")
            continue
        clashes += 1
        print(f"FAIL  {short}: {full}. A call by the short name reaches the hook of each, so the "
              f"rules of {', '.join(f'{p}:{short}' for p in with_kb)} can reach the wrong skill.")
        print("      Rename one of them so the short names differ (its folder and the name: line "
              "in its SKILL.md), for example: " + "; ".join(f"{p}:{short} -> {p}-{short}" for p, _ in owners))
    print(f"\n{clashes} clashes" + ("" if clashes else "; every skill with a knowledge base has a unique short name"))
    return 1 if clashes else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("plugin_dir")
    p.add_argument("--skill", action="append", default=[])
    p = sub.add_parser("migrate")
    p.add_argument("kb_dir")
    p.add_argument("--write", action="store_true")
    p = sub.add_parser("validate")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("export", add_help=False)
    p.add_argument("args", nargs=argparse.REMAINDER)  # passed on to kb_export.py unchanged
    p = sub.add_parser("sync")
    p.add_argument("upstream_skill")
    p.add_argument("local_skill")
    p.add_argument("--write", action="store_true")
    p = sub.add_parser("clashes")
    p.add_argument("paths", nargs="*")
    args = ap.parse_args(argv)
    if args.cmd == "validate":
        return check_kb.main(args.paths)
    if args.cmd == "export":
        return kb_export.main(args.args)
    return {"init": cmd_init, "migrate": cmd_migrate, "sync": cmd_sync, "clashes": cmd_clashes}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
