#!/usr/bin/env python3
"""Registry, entry versions, eval cases and stale detection for knowledge-base entries.

Usage:
  kb_registry.py build PATH [PATH ...] --out registry.json [--markdown registry.md]
  kb_registry.py check PATH [PATH ...] --registry registry.json
  kb_registry.py stale PATH [PATH ...] [--upstream-commit SHA] [--max-age DAYS] [--strict]
PATH is a skill folder or a knowledge-base/ folder, as for check_kb.py.

build  writes one index of every entry, generated from the files. The files are the
       source of truth; the registry is never edited by hand. Its git history is the
       record of each entry's version changes.
check  fails when the registry no longer matches the files, when an entry's content
       changed without its version going up by one, or when an evidence id has no
       valid eval case (knowledge-base/evals/<id>.json, see eval.schema.json).
stale  lists entries to look at during the monthly sync:
         stale-line    an overrides: line is gone from upstream (check_kb.py also fails it)
         stale-verify  never verified, verified more than --max-age days ago, or verified
                       against an upstream commit other than --upstream-commit
         obsolete      status: demoted; the owner decides whether to remove it
       Exit 0 unless --strict and something is listed.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_kb import KIND, collect, check_file, validate  # noqa: E402
from inject_rules import parse_frontmatter  # noqa: E402

EVAL_SCHEMA = json.loads((HERE / "eval.schema.json").read_text(encoding="utf-8"))
# Frontmatter that tracks the entry's state, not its content: changing it needs no new version.
STATE_KEYS = ("version", "status", "evidence", "verified", "upstream_commit")


def content_hash(meta, body):
    content = {k: v for k, v in meta.items() if k not in STATE_KEYS}
    return hashlib.sha256((json.dumps(content, sort_keys=True) + "\n" + body).encode()).hexdigest()[:16]


def eval_id(ref):
    return ref.removeprefix("evals/").removesuffix(".json")


def load_eval(kb, ref):
    """(hash, or None if the case file is missing or broken; problems) for one evidence id."""
    f = kb / "evals" / f"{eval_id(ref)}.json"
    if not f.is_file():
        return None, []
    raw = f.read_bytes()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, [f"eval: {f.name} is not valid JSON ({e.msg})"]
    return hashlib.sha256(raw).hexdigest()[:16], [f"eval: {f.name}: {e}" for e in validate(data, EVAL_SCHEMA)]


def entries(paths, base):
    """One record per entry file, paths relative to base. Returns (records, eval problems by path)."""
    files, _ = collect(paths)
    records, problems = [], {}
    for f in files:
        kb = f.parent.parent
        if f.parent.name not in KIND or kb.name != "knowledge-base":
            continue  # check_kb.py reports layout errors
        meta, body = parse_frontmatter(f.read_text(encoding="utf-8"))
        rel = Path(os.path.relpath(f, base)).as_posix()
        evals, errs = {}, []
        for ref in meta.get("evidence", []):
            h, e = load_eval(kb, ref)
            evals[eval_id(ref)] = h
            errs += e
            if h is None and not e and meta.get("status") == "active":
                errs.append(f"eval: status active needs evals/{eval_id(ref)}.json")
        if errs:
            problems[rel] = errs
        records.append({
            "path": rel,
            "skill": kb.parent.name,
            "kind": meta.get("kind", KIND[f.parent.name]),
            "version": meta.get("version"),
            "status": meta.get("status"),
            "verified": meta.get("verified"),
            "upstream_commit": meta.get("upstream_commit"),
            "evals": evals,
            "hash": content_hash(meta, body),
        })
    return records, problems


def markdown(records):
    rows = ["| Skill | Entry | Kind | Version | Status | Verified | Evidence |", "|---|---|---|---|---|---|---|"]
    for r in records:
        ev = ", ".join(f"{k}{'' if h else ' (missing)'}" for k, h in r["evals"].items())
        rows.append(f"| {r['skill']} | {r['path']} | {r['kind']} | {r['version'] or '-'} | {r['status'] or '-'} "
                    f"| {r['verified'] or '-'} | {ev or '-'} |")
    return "\n".join(rows) + "\n"


def compare(now, old):
    """Problems between the entries as they are now and the registry on disk."""
    problems = []
    old_by_path = {r["path"]: r for r in old}
    for r in now:
        o = old_by_path.pop(r["path"], None)
        if o is None:
            problems.append(f"{r['path']}: not in the registry; run build")
            continue
        v, ov = r["version"], o["version"]
        if isinstance(v, int) and isinstance(ov, int):
            if r["hash"] != o["hash"] and v == ov:
                problems.append(f"{r['path']}: content changed but version is still {v}; raise it to {v + 1}")
                continue
            if v < ov or v > ov + 1:
                problems.append(f"{r['path']}: version went from {ov} to {v}; raise it by one per change")
                continue
        if r != o:
            problems.append(f"{r['path']}: registry is out of date; run build")
    problems += [f"{p}: in the registry but the file is gone; run build" for p in old_by_path]
    return problems


def stale(records, files, upstream_commit=None, max_age=90, today=None):
    """{path: [reasons]} for entries worth a look during the sync. files maps path to the file."""
    today = today or date.today()
    out = {}
    for r in records:
        why = [p.replace("stale:", "stale-line:", 1) for p in check_file(files[r["path"]]) if p.startswith("stale:")]
        if not r["verified"]:
            why.append("stale-verify: never checked against upstream")
        else:
            age = (today - date.fromisoformat(r["verified"])).days
            if age > max_age:
                why.append(f"stale-verify: last checked {age} days ago (limit {max_age})")
        if upstream_commit:
            c = r["upstream_commit"]
            if not c:
                why.append("stale-verify: no upstream_commit recorded")
            elif not (upstream_commit.startswith(c) or c.startswith(upstream_commit)):
                why.append(f"stale-verify: checked against {c[:12]}, upstream is now {upstream_commit[:12]}")
        if r["status"] == "demoted":
            why.append("obsolete: demoted, its evals pass without it; the owner decides on removal")
        if why:
            out[r["path"]] = why
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["build", "check", "stale"])
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out")
    ap.add_argument("--markdown")
    ap.add_argument("--registry")
    ap.add_argument("--upstream-commit")
    ap.add_argument("--max-age", type=int, default=90)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)

    if a.command == "build":
        if not a.out:
            ap.error("build needs --out")
        out = Path(a.out)
        records, problems = entries(a.paths, out.parent)
        out.write_text(json.dumps({"entries": records}, indent=2) + "\n", encoding="utf-8")
        if a.markdown:
            Path(a.markdown).write_text(markdown(records), encoding="utf-8")
        print(f"wrote {len(records)} entries to {out}")
        for path, errs in problems.items():
            print(f"  ~ warn {path}: " + "; ".join(errs))
        return 0

    if a.command == "check":
        if not a.registry:
            ap.error("check needs --registry")
        reg = Path(a.registry)
        if not reg.is_file():
            print(f"FAIL {reg} does not exist; run build")
            return 1
        records, problems = entries(a.paths, reg.parent)
        found = compare(records, json.loads(reg.read_text(encoding="utf-8"))["entries"])
        found += [f"{p}: {e}" for p, errs in problems.items() for e in errs]
        for p in found:
            print(f"FAIL {p}")
        print(f"\n{len(records)} entries, {len(found)} problems")
        return 1 if found else 0

    base = Path.cwd()
    records, _ = entries(a.paths, base)
    listed = stale(records, {r["path"]: base / r["path"] for r in records}, a.upstream_commit, a.max_age)
    for path, why in listed.items():
        print(path)
        for w in why:
            print(f"  - {w}")
    print(f"\n{len(listed)}/{len(records)} entries to look at")
    return 1 if a.strict and listed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
