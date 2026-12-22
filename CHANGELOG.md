# Changelog

Pull request numbers refer to this repo. The plugin version is in `.claude-plugin/plugin.json`.

## Unreleased

Entry format 1 is defined (`docs/entry-format.md`) with a compatibility policy and a test that guards it. Older entries without `kind:` keep working, with a warning.

Added:
- CI on every pull request and push to `main`: unit tests, `check_kb.py`, shell syntax of the e2e test (#11).
- `docs/baseline.md`: the real Claude Code test of the rules hook, 6 passed and 0 failed on 2026-12-21 (#11).
- `docs/roadmap.md`: stages 2 to 6 (#11).
- `entry.schema.json` for entry frontmatter (`kind`, `version`, `status`, `source`, `overrides`, `read_when`, `evidence`, `verified`, `upstream_commit`), validated by `check_kb.py`; two rules overriding the same upstream line fail (#12).
- `kb.py`, one command for `init`, `migrate`, `validate`, `export` and `sync` (#13).
- `kb_registry.py`: a registry generated from the entries, version checks, eval cases (`eval.schema.json`) and stale detection (#14).
- `kb_trust.py` and `docs/security.md`: manifest, allowlist, pin and signature check for entries and hooks; not yet run by the hook (#15).
- `kb_export.py --format text|json|agents-md`, several skills per export, `--out` and `--check` (#16).
- The hook runs the trust check whenever a trust file exists and withholds all local text when it fails (fail closed); `kb.py init` also copies `kb_trust.py` (#18).
- `kb_lifecycle.py`: record eval results per entry and propose status moves from them; running an eval stays manual (#17).
- `docs/entry-format.md`, `docs/migration.md`, this changelog, and `tests/test_format_v1.py`.

Fixed:
- The hook also serves a skill invoked by its short name (`kbtest-plot` instead of `kbtest:kbtest-plot`) when its own plugin has a skill of that name. The real Claude Code test on 2026-12-22 failed 1 of 6 runs because Claude used the short name.
- `kb.py clashes` finds skills with the same short name in two plugins and suggests a rename when one of them has a knowledge base, since a short-name call reaches both hooks.
- One test case format everywhere: `knowledge-base/evals/<id>.json` per `eval.schema.json`. The README's step 3 and the skill's step 3 named skill-creator's folder format, which `check_kb.py` fails and the registry and lifecycle tools do not read; the README's step 5 named an `evaluations/` grading folder that does not exist; the skill's step 7 named a hand-kept `MAINTENANCE.md` line in place of `kb_registry.py`.
- `kb_lifecycle.py record` and `propose` report a missing or broken eval case file instead of stopping with a traceback; `propose` flags the entry for review.
- `docs/security.md` gives the trust file's format and how to create it; `pin` never created it, and the format was only in `kb_trust.py`'s docstring.
- The README says how to get the command line tools (clone the repo, Python 3.11 or later) and that its commands run from the repo root.
- Unit tests no longer fail for a developer who has a trust file: the tests that run the hook or the export use an empty `HOME` and no `KB_TRUST_FILE` (`tests/isolate_env.py`).

Changed:
- Word limits count the body only, not the frontmatter (#13).
- `check_kb.py` fails frontmatter values that still start with `TODO` (#13).

## 0.2.0 (2026-12-21)

- Knowledge base split into `rules/` (applied on every run) and `my-reference/` (read when relevant).
- Rules hook `inject_rules.py` for Claude Code, `kb_export.py` for bots, real Claude Code test in `tests/e2e/` (#10).
- Scan and extract labels given an order and a default (#5 to #8), and the README note on the fork's cleanup updated (#9).

## 0.1.0 (2026-12-20)

- Guide, template and the knowledge-base skill (#1), English only with scan mode (#2), packaged as a plugin (#3), extract mode (#4).
