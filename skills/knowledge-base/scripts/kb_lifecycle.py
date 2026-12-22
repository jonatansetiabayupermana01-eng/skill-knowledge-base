#!/usr/bin/env python3
"""Knowledge lifecycle: record eval results per entry and propose status moves from them.

Usage:
  kb_lifecycle.py record CASE_JSON --arm with|without --passed N --runs N [--date YYYY-MM-DD] [--upstream-commit SHA]
  kb_lifecycle.py propose PATH [PATH ...] [--min-pass 0.8] [--write]
PATH is a skill folder or a knowledge-base/ folder, as for check_kb.py.

record   appends one result to an eval case (knowledge-base/evals/<id>.json) and checks the
         file against eval.schema.json. Running the eval is done by hand or by another tool;
         a run calls a model and costs quota, so nothing here runs one.
propose  reads the newest "with" and "without" result of every eval case an entry names and
         lists moves:
           needs-a-case -> ready    every evidence id has a case file
           ready        -> active   every case passes with the entry (rate >= --min-pass)
                                    and does worse without it
           active       -> demoted  every case passes without the entry: upstream caught up
           demoted      -> active   a case fails again without the entry
           demoted      -> remove   proposed only; the owner deletes the file, never this tool
         An active entry whose newest "with" run fails is flagged for review, not moved.
         --write changes the status: line of each moved entry, so the move is a reviewable
         diff; then rebuild the registry (kb_registry.py build). Exit 0.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_kb import KIND, collect, validate  # noqa: E402
from inject_rules import parse_frontmatter  # noqa: E402
from kb_registry import EVAL_SCHEMA, eval_id  # noqa: E402

STATUS_RE = re.compile(r"^status:[^\n]*$", re.M)


def record(case, arm, passed, runs, day=None, upstream_commit=None):
    """Append one result to the case file. Returns problems; writes only when there are none."""
    data, problem = load_case(case)
    if problem:
        return [problem]
    result = {"date": (day or date.today()).isoformat(), "arm": arm, "passed": passed, "runs": runs}
    if upstream_commit:
        result["upstream_commit"] = upstream_commit
    data.setdefault("results", []).append(result)
    problems = [f"{case.name}: {e}" for e in validate(data, EVAL_SCHEMA)]
    if passed > runs:
        problems.append(f"{case.name}: passed {passed} is more than runs {runs}")
    if not problems:
        case.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return problems


def load_case(case):
    """(data, None) or (None, problem) for a missing or broken case file, instead of a traceback."""
    try:
        return json.loads(case.read_text(encoding="utf-8")), None
    except OSError:
        return None, f"{case}: no such eval case; write knowledge-base/evals/<id>.json first"
    except json.JSONDecodeError as e:
        return None, f"{case.name}: not valid JSON ({e.msg})"


def newest(results, arm):
    """Newest result of one arm: latest date, and the later one in the list on a tie."""
    rows = [(r["date"], i, r) for i, r in enumerate(results) if r.get("arm") == arm]
    return max(rows)[2] if rows else None


def rate(r):
    return r["passed"] / r["runs"]


def propose_one(meta, kb, min_pass):
    """(new status or None, reason) for one entry."""
    status, ids = meta.get("status"), [eval_id(e) for e in meta.get("evidence", [])]
    cases = {i: kb / "evals" / f"{i}.json" for i in ids}
    if status == "needs-a-case":
        if ids and all(f.is_file() for f in cases.values()):
            return "ready", "every evidence id has a case file"
        return None, ""
    if not ids or not all(f.is_file() for f in cases.values()):
        return None, ""
    arms = {}
    for i, f in cases.items():
        data, problem = load_case(f)
        if problem:
            return "review", problem
        results = data.get("results", [])
        arms[i] = (newest(results, "with"), newest(results, "without"))
    if any(w is None or wo is None for w, wo in arms.values()):
        return None, ""
    summary = ", ".join(f"{i}: with {w['passed']}/{w['runs']}, without {wo['passed']}/{wo['runs']}"
                        for i, (w, wo) in arms.items())
    helps = all(rate(w) >= min_pass and rate(wo) < rate(w) for w, wo in arms.values())
    not_needed = all(rate(wo) >= min_pass for _, wo in arms.values())
    if status == "ready" and helps:
        return "active", summary
    if status == "active":
        if not_needed:
            return "demoted", summary
        if any(rate(w) < min_pass for w, _ in arms.values()):
            return "review", "fails even with the entry: " + summary
    if status == "demoted":
        if not not_needed:
            return ("active" if helps else "review"), "fails again without the entry: " + summary
        return "remove", "still passes without it; the owner decides: " + summary
    return None, ""


def propose(paths, min_pass=0.8, write=False):
    """List of (path, old status, new status, reason). With write, updates status: lines."""
    files, _ = collect(paths)
    moves = []
    for f in files:
        kb = f.parent.parent
        if f.parent.name not in KIND or kb.name != "knowledge-base":
            continue
        text = f.read_text(encoding="utf-8")
        meta, _ = parse_frontmatter(text)
        if "kind" not in meta:
            continue  # not migrated to the schema yet
        new, why = propose_one(meta, kb, min_pass)
        if not new:
            continue
        moves.append((f, meta["status"], new, why))
        if write and new not in ("remove", "review"):
            f.write_text(STATUS_RE.sub(f"status: {new}", text, count=1), encoding="utf-8")
    return moves


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("record")
    p.add_argument("case")
    p.add_argument("--arm", required=True, choices=["with", "without"])
    p.add_argument("--passed", required=True, type=int)
    p.add_argument("--runs", required=True, type=int)
    p.add_argument("--date", type=date.fromisoformat)
    p.add_argument("--upstream-commit")
    p = sub.add_parser("propose")
    p.add_argument("paths", nargs="+")
    p.add_argument("--min-pass", type=float, default=0.8)
    p.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "record":
        problems = record(Path(a.case), a.arm, a.passed, a.runs, a.date, a.upstream_commit)
        for p in problems:
            print(f"FAIL {p}")
        if not problems:
            print(f"recorded {a.arm} {a.passed}/{a.runs} in {a.case}")
        return 1 if problems else 0

    moves = propose(a.paths, a.min_pass, a.write)
    for f, old, new, why in moves:
        verb = "flag" if new == "review" else ("propose" if new == "remove" or not a.write else "moved")
        print(f"{verb:7} {f}: {old} -> {new} ({why})")
    print(f"\n{len(moves)} proposals" + ("; rebuild the registry" if a.write and moves else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
