#!/usr/bin/env python3
"""Check knowledge-base files against the skill-knowledge-base guide (beta).

Usage: python3 check_kb.py PATH [PATH ...]
Each PATH is a knowledge-base .md file, a knowledge-base/ folder, or a skill
folder that contains one. Exit code 0 when every check passes, 1 otherwise.

A skill's knowledge-base/ has two folders:
  rules/         applied every time the skill runs (injected by the hook)
  my-reference/  opened only when its "Read when" situation applies

Checks the rules a machine can check:
  layout    every .md file sits in rules/ or my-reference/
  header    no YAML header with name: or description:
  words     rules/ at most 150 words, my-reference/ at most 300
  rules     frontmatter with source: case or user; Evidence (case) or Stated by (user)
  stale     each overrides: line still exists in an upstream file of the skill
  read-when a my-reference/ file has a "Read when ..." line that does not force loading
  misplaced a my-reference/ file that goes against upstream belongs in rules/
  budget    the text the hook adds for one skill stays under Claude Code's 10,000-character cap
  schema    frontmatter matches entry.schema.json (files without kind: only warn until migrated)
  conflict  no two rules of one skill override the same upstream line
  todo      no frontmatter value still starts with TODO (left by kb.py migrate)
Registry, entry versions, eval cases and stale-verify checks are in kb_registry.py.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inject_rules import CAP, build_context, parse_frontmatter, parse_rule, read_when  # noqa: E402

SCHEMA = json.loads((Path(__file__).resolve().parent / "entry.schema.json").read_text(encoding="utf-8"))
KIND = {"rules": "rule", "my-reference": "reference"}

FOLDERS = ("rules", "my-reference")
MAX_WORDS = {"rules": 150, "my-reference": 300}
BANNED = [
    r"\bselalu\b", r"sebelum menjawab", r"\balways\b", r"before answering",
    r"every time", r"take precedence", r"\bwins?\b",
]
HEADER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)
TYPES = {"string": str, "integer": int, "array": list, "object": dict}


def validate(value, schema, where=""):
    """Errors of value against the JSON Schema subset entry.schema.json uses.
    ponytail: hand-rolled to stay stdlib-only; use the jsonschema package if the schema
    needs keywords beyond SUPPORTED (a unit test fails when it does)."""
    t = schema.get("type")
    if t and (not isinstance(value, TYPES[t]) or isinstance(value, bool)):
        return [f"{where or 'frontmatter'}: must be {t}"]
    errs = []
    if "const" in schema and value != schema["const"]:
        errs.append(f"{where}: must be {schema['const']}")
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{where}: must be one of {', '.join(map(str, schema['enum']))}, got {value}")
    if "minimum" in schema and isinstance(value, int) and value < schema["minimum"]:
        errs.append(f"{where}: must be at least {schema['minimum']}")
    if "minLength" in schema and isinstance(value, str) and len(value) < schema["minLength"]:
        errs.append(f"{where}: must not be empty")
    if "pattern" in schema and isinstance(value, str) and not re.search(schema["pattern"], value):
        errs.append(f"{where}: does not match {schema['pattern']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{where}: needs at least {schema['minItems']} item")
        for i, item in enumerate(value):
            errs += validate(item, schema.get("items", {}), f"{where}[{i}]")
    if isinstance(value, dict):
        errs += [f"{k}: required" for k in schema.get("required", []) if k not in value]
        props = schema.get("properties", {})
        for k, v in value.items():
            if k in props:
                errs += validate(v, props[k], k)
            elif schema.get("additionalProperties") is False:
                errs.append(f"{k}: unknown field")
    for sub in schema.get("allOf", []):
        errs += validate(value, sub, where)
    if "if" in schema and not validate(value, schema["if"], where):
        errs += validate(value, schema.get("then", {}), where)
    return errs


def kb_root(path):
    for parent in [path, *path.parents]:
        if parent.name == "knowledge-base":
            return parent
    return None


def collect(paths):
    files, kbs = [], []
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix == ".md":
            files.append(p)
            kb = kb_root(p)
        elif p.is_dir():
            kb = p if p.name == "knowledge-base" else p / "knowledge-base"
            files.extend(sorted(kb.rglob("*.md")))
        else:
            continue
        if kb is not None and kb not in kbs:
            kbs.append(kb)
    return files, kbs


def upstream_text(skill_dir):
    """All upstream Markdown of the skill: everything outside knowledge-base/."""
    parts = []
    for f in sorted(skill_dir.rglob("*.md")):
        if "knowledge-base" not in f.relative_to(skill_dir).parts:
            parts.append(f.read_text(encoding="utf-8"))
    return "\n".join(parts)


def check_file(path, warnings=None):
    """Problems that fail the file; notes that only warn go into warnings, if given."""
    problems = []
    text = path.read_text(encoding="utf-8")
    kb = kb_root(path)
    folder = path.parent.name if kb is not None and path.parent.parent == kb else None
    if folder not in FOLDERS:
        return ["layout: file must sit in knowledge-base/rules/ or knowledge-base/my-reference/"]

    meta, body_text = parse_frontmatter(text)
    if "kind" in meta:
        problems += [f"schema: {e}" for e in validate(meta, SCHEMA)]
        if meta["kind"] != KIND[folder]:
            problems.append(f"schema: kind is {meta['kind']}, but a file in {folder}/ is kind: {KIND[folder]}")
    elif warnings is not None:
        warnings.append("schema: no kind: field yet; run kb.py migrate or add kind, version and status (see TEMPLATE.md)")
    for key, value in meta.items():
        if any(str(v).startswith("TODO") for v in (value if isinstance(value, list) else [value])):
            problems.append(f"todo: fill in {key}: left by kb.py migrate")

    m = HEADER_RE.match(text)
    if m and re.search(r"^(name|description)\s*:", m.group(1), re.M):
        problems.append("header: file has a name/description header, so it can be mistaken for a skill")

    if folder == "rules":
        overrides, source, body = parse_rule(path)
        words = len(body.split())
        if not m:
            problems.append("rules: no frontmatter; add source: case or source: user")
        elif source not in ("case", "user"):
            problems.append(f"rules: source must be case or user, got: {source or 'nothing'}")
        if source == "case" and "**Evidence:**" not in body:
            problems.append("rules: source: case needs an **Evidence:** line")
        if source == "user" and "**Stated by:**" not in body:
            problems.append("rules: source: user needs a **Stated by:** line")
        if not body:
            problems.append("rules: the rule text is empty")
        up = upstream_text(kb.parent)
        for line in overrides:
            if line not in up:
                problems.append(f'stale: upstream no longer contains the overridden line "{line[:100]}"')
    else:
        words = len(body_text.split())
        when = [read_when(path)] if read_when(path) else []
        if not when:
            problems.append('read-when: add a "Read when <situation>." line; the hook lists it')
        for line in when:
            hits = [b for b in BANNED if re.search(b, line, re.I)]
            if hits:
                problems.append(f"read-when: line forces loading or priority ({', '.join(hits)}); "
                                "put an always-applied entry in rules/ instead")
        if re.search(r"\bCORRECTION\b", text) or (m and re.search(r"^overrides\s*:", m.group(1), re.M)):
            problems.append("misplaced: entry goes against upstream; move it to rules/ with an overrides: line")

    if words > MAX_WORDS[folder]:
        problems.append(f"words: {words} words, limit {MAX_WORDS[folder]} in {folder}/; split it by topic")
    return problems


def check_conflicts(kb):
    """Two rules of one skill that override the same upstream line contradict each other."""
    seen, problems = {}, []
    rules_dir = kb / "rules"
    for path in sorted(rules_dir.glob("*.md")) if rules_dir.is_dir() else []:
        for line in parse_rule(path)[0]:
            if line in seen:
                problems.append(f'conflict: {seen[line]} and {path.name} both override "{line[:100]}"; merge them')
            else:
                seen[line] = path.name
    return problems


def check_budget(kb):
    text = build_context(kb.parent.name, kb) or ""
    if len(text) > CAP:
        return [f"budget: hook text is {len(text)} characters, limit {CAP}; shorten rules/ or merge reference entries"]
    return []


def main(argv):
    if not argv:
        print(__doc__.strip())
        return 2
    files, kbs = collect(argv)
    if not files:
        print("no knowledge-base .md files found")
        return 1
    failed = 0
    warned = 0
    for f in files:
        warnings = []
        problems = check_file(f, warnings)
        if problems:
            failed += 1
            print(f"FAIL {f}")
        else:
            print(f"ok   {f}")
        for p in problems:
            print(f"  - {p}")
        for w in warnings:
            warned += 1
            print(f"  ~ warn {w}")
    budget_failed = 0
    for kb in kbs:
        for p in check_budget(kb) + check_conflicts(kb):
            budget_failed += 1
            print(f"FAIL {kb}\n  - {p}")
    print(f"\n{len(files) - failed}/{len(files)} files pass" + (f", {warned} warnings" if warned else ""))
    return 1 if failed or budget_failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
