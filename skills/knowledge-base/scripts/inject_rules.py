#!/usr/bin/env python3
"""Claude Code hook: add a skill's knowledge-base rules to context when that skill runs.

Copy this file to <plugin>/hooks/inject_rules.py and use templates/hooks.json.
Claude Code calls it on two events:
  - PreToolUse, matcher "Skill": Claude invoked the skill (tool_input.skill).
  - UserPromptExpansion: the user typed /skill (command_name).

When the invoked skill has a knowledge-base/ folder, it prints a
hookSpecificOutput.additionalContext JSON object holding:
  - a header saying the text is local and wins over the upstream lines it names,
  - every file in knowledge-base/rules/ (always applied),
  - an index of knowledge-base/my-reference/ (file name + "Read when" line), so the
    model knows the reference entries exist and opens one only when it applies.
For any other skill or tool it prints nothing and exits 0.

Usage: inject_rules.py --skills-root DIR [--plugin-name NAME]
Trust check: when a trust file exists (KB_TRUST_FILE, else
~/.config/skill-knowledge-base/trust.json), the plugin must pass kb_trust.py, which
sits next to this file; on failure no local text is added, only a notice. With no trust
file the check is off. See docs/security.md.
Test switches: KB_RULES_LOG=<file> logs each call; KB_RULES_OFF_FILE=<file> disables
the hook while that file exists.
"""
import argparse
import json
import os
import sys
from pathlib import Path

CAP = 9500  # Claude Code moves additionalContext over 10,000 characters to a file.
DEFAULT_TRUST = "~/.config/skill-knowledge-base/trust.json"


LIST_KEYS = ("overrides", "evidence")  # always lists, even with one value
INT_KEYS = ("version",)


def parse_frontmatter(text):
    """Return (fields, body). Reads a flat YAML subset: `key: value`, `key: [a, b]`,
    `key:` followed by `  - item` lines, and a repeated key, which adds to a list.
    Kept stdlib-only because this file is copied into plugins on its own."""
    meta, body = {}, text
    if not text.startswith("---\n"):
        return meta, body.strip()
    end = text.find("\n---", 4)
    if end == -1:
        return meta, body.strip()
    key = None
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.lstrip().startswith("- ") and key:
            meta.setdefault(key, [])
            if isinstance(meta[key], list):
                meta[key].append(line.strip()[2:].strip().strip('"'))
            continue
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if " #" in value and not value.startswith('"'):
            value = value.split(" #", 1)[0].strip()
        if value.startswith("[") and value.endswith("]"):
            items = [v.strip().strip('"') for v in value[1:-1].split(",") if v.strip()]
            if key in LIST_KEYS:
                meta.setdefault(key, []).extend(items)
            else:
                meta[key] = items
            continue
        value = value.strip('"')
        if not value:
            continue  # a block list may follow
        if key in INT_KEYS and value.isdigit():
            value = int(value)
        if key in LIST_KEYS:
            meta.setdefault(key, []).append(value)
        else:
            meta[key] = value
    return meta, text[end + 4:].strip()


def parse_rule(path):
    """Return (overrides, source, body) from a rules/ file."""
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    return list(meta.get("overrides", [])), meta.get("source", ""), body


def read_when(path):
    """The entry's "Read when" line: the read_when: field, else a body line."""
    meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
    if meta.get("read_when"):
        return "Read when " + str(meta["read_when"])
    for line in body.splitlines():
        if line.strip().lower().startswith("read when"):
            return line.strip()
    return ""


def build_context(skill, kb_dir, with_index=True):
    """Text for the model, or None when the skill has nothing local to add."""
    rules = []
    rules_dir = kb_dir / "rules"
    for path in sorted(rules_dir.glob("*.md")) if rules_dir.is_dir() else []:
        overrides, _, body = parse_rule(path)
        if not body:
            continue
        head = f"[{path.name}]"
        if overrides:
            head += " replaces upstream line: " + " | ".join(f'"{o}"' for o in overrides)
        rules.append(head + "\n" + body)
    index = []
    ref_dir = kb_dir / "my-reference"
    if with_index and ref_dir.is_dir():
        for path in sorted(ref_dir.glob("*.md")):
            when = read_when(path)
            index.append(f"- knowledge-base/my-reference/{path.name}" + (f": {when}" if when else ""))
    if not rules and not index:
        return None
    text = (
        f"Local additions for skill {skill}. They come from the skill's knowledge-base/ "
        "folder, which is local: upstream skills never ship a knowledge-base/ folder."
    )
    if rules:
        text += (
            "\n\nRules (knowledge-base/rules/). They apply every time this skill runs. "
            "Where a rule names an upstream line, the rule wins and that line no longer applies.\n\n"
            + "\n\n".join(rules)
        )
    if index:
        text += (
            "\n\nReference entries (knowledge-base/my-reference/). Open one only when its "
            "situation applies:\n" + "\n".join(index)
        )
    return text


def skill_name_from(event):
    if event.get("hook_event_name") == "PreToolUse":
        if event.get("tool_name") != "Skill":
            return None
        return (event.get("tool_input") or {}).get("skill")
    if event.get("hook_event_name") == "UserPromptExpansion":
        return event.get("command_name")
    return None


def handle(event, skills_root, plugin_name=""):
    """Return (skill name, context text or None) for one hook event."""
    raw = skill_name_from(event)
    if not raw:
        return None, None
    prefix, sep, short = raw.rpartition(":")
    if plugin_name:
        # A plugin's hook serves only that plugin's own skills. Claude sometimes invokes a
        # plugin skill by its short name (seen in the real Claude Code test), so a bare name
        # is served when this plugin has a skill of that name. Limit: if two installed plugins
        # both have that skill name, a bare call reaches both hooks.
        if sep and prefix != plugin_name:
            return raw, None
    elif sep:
        return raw, None  # without a plugin name, only bare skill names are served
    kb_dir = Path(skills_root) / short / "knowledge-base"
    context = build_context(raw, kb_dir) if kb_dir.is_dir() else None
    if context:
        why = trust_failure(Path(skills_root).parent)
        if why:
            print(f"knowledge-base rules for {raw} withheld: {why}", file=sys.stderr)
            return raw, (
                f"The local knowledge-base rules for skill {raw} were NOT loaded because "
                f"the trust check failed: {why[:1500]}\nFollow the upstream skill only, and tell "
                "the user, so they can review the plugin change and run kb_trust.py verify or pin."
            )
    return raw, context


def trust_failure(plugin_root):
    """None when the trust check passes or is off, else why it failed (fail closed).
    Off only when KB_TRUST_FILE is unset and the default trust file does not exist.
    See docs/security.md."""
    path = os.environ.get("KB_TRUST_FILE")
    if not path:
        path = os.path.expanduser(DEFAULT_TRUST)
        if not os.path.exists(path):
            return None
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import kb_trust
    except ImportError:
        return "kb_trust.py is missing next to the hook"
    errors = kb_trust.check(plugin_root, path)
    return "; ".join(errors) or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skills-root", required=True)
    ap.add_argument("--plugin-name", default="")
    args = ap.parse_args()
    off = os.environ.get("KB_RULES_OFF_FILE")
    if off and os.path.exists(off):
        return 0
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    skill, context = handle(event, args.skills_root, args.plugin_name)
    log = os.environ.get("KB_RULES_LOG")
    if log and skill:
        with open(log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"event": event.get("hook_event_name"), "skill": skill,
                                 "injected_chars": len(context or "")}) + "\n")
    if not context:
        return 0
    if len(context) > CAP:
        print(f"knowledge-base text for {skill} is {len(context)} characters; "
              f"Claude Code shows only a preview above 10,000", file=sys.stderr)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event["hook_event_name"],
                                             "additionalContext": context}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
