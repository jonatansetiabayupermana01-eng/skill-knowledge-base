# Roadmap, stages 2 to 6

Status: plan for the owner to approve. Nothing here is built yet. Stage 1 (real E2E, CI, baseline) is done; see `docs/baseline.md`.

One change to the original order: the entry schema (part of stage 3) comes first, before the CLI. The registry, lifecycle and signing all read fields that only the schema defines, and `migrate` should write entries in the new format, not the old one. The rest of stage 3 stays in place.

Rule logic, such as "a local rule wins over the upstream line it names" and "no two rules conflict", is checked by ordinary lint in `check_kb.py` plus the schema, with unit tests for each case.

## Stage 3a: entry schema (first)

Done in the pull request that adds `skills/knowledge-base/scripts/entry.schema.json`. The schema sits next to the scripts because plugins copy that folder. Step 4 checks only for two rules overriding one line: the hook already prints the overridden line above each rule, and none of the 12 rules in work-plugins repeat it in their text, so requiring that would fail them all for no gain.

**Exists:** rules have hand-parsed frontmatter (`overrides`, `source`); reference entries have no frontmatter, only a "Read when" line in the body. Evidence and status live in prose or in the plugin repo's `MAINTENANCE.md`.

**Gap:** no machine-readable format that other tools can validate; no version or status per entry.

**Steps:**
1. Write `skills/knowledge-base/scripts/entry.schema.json` (JSON Schema, readable by any tool) for the frontmatter of both entry types. Proposed fields: `kind` (rule | reference), `version` (integer, raised on every content change), `source` (case | user), `overrides` (list), `read_when` (reference only, moves out of the body), `status` (needs-a-case | ready | active | demoted), `evidence` (list of eval ids), `verified` and `upstream_commit` (date and upstream commit of the last check).
2. Keep the frontmatter a flat YAML subset (strings, integers, lists of strings) so the scripts stay stdlib-only and need no PyYAML.
3. `check_kb.py` validates against the schema; old files without the new fields give a warning, not a failure, until they are migrated.
4. Conflict lint in `check_kb.py`: two rules in one skill that override the same upstream line fail.


## Stage 2: one-command CLI

Done: `skills/knowledge-base/scripts/kb.py`, see the README's "Command line". `sync` copies one upstream skill folder that the caller has fetched; moving work-plugins' registry-driven `sync.py` here is left for later, because that script depends on work-plugins' own registry.

**Exists:** `check_kb.py` (validate), `kb_export.py` (export). The migration steps are in the README, and the scripts used for work-plugins PR #19 were never committed. The sync script lives in work-plugins (`scripts/sync.py`), not here. No `init`.

**Gap:** five separate entry points, two of them missing.

**Steps:**
1. `kb.py` with subcommands that call the existing scripts: `validate`, `export`.
2. `init <skill>`: creates `knowledge-base/rules/` and `my-reference/` and copies `hooks.json` and `inject_rules.py` into the plugin.
3. `migrate <kb>`: flat folder to the two folders, written in the 3a schema. Dry run by default; writes only with `--write`.
4. `sync`: move the generic part of work-plugins' `sync.py` here, so both repos use one copy.


## Stage 3b: registry, reproducible eval, stale detection

Done in the pull request that adds `skills/knowledge-base/scripts/kb_registry.py` and `eval.schema.json`. Entry versions are enforced there too: content change without `version` going up by one fails `check`. The registry is generated per plugin by `kb_registry.py build`; when the stage 2 CLI lands, `kb.py registry` can call it. Not done yet: `results` in eval cases are recorded by hand until stage 5 `measure`.

**Exists:** stale check on the `overrides:` line. Registry kept by hand in `MAINTENANCE.md`.

**Gap:** registry and files can disagree; evals are not tied to entries in a reproducible way; an entry whose upstream line still exists but is no longer needed is not detected.

**Steps:**
1. `kb.py registry` builds the registry from the entries' frontmatter. The files are the source of truth; the generated table replaces the hand-kept one.
2. Each eval id in `evidence` points to a test case file with prompt, pass criteria, model and a fixed number of runs, so a rerun uses the same settings.
3. Stale gets two levels: `stale-line` (exists today) and `stale-verify` (the upstream commit has changed since `verified`).

## Stage 4: runtime integration

Done: `kb_export.py --format text|json|agents-md`, several skills in one export, `--out` and `--check`. A test checks that every format carries every rule; on work-plugins' 44 knowledge bases all 14 rules appear in all three formats. Exports keep the hook's choice of entries: every rule with text, whatever its `status`. Filtering by status belongs to stage 5.

**Exists:** Claude Code hook (`inject_rules.py`) and plain-text export (`kb_export.py`), both built from one function, `build_context`.

**Gap:** only one text format for bots; nothing checks that every runtime got every rule.

**Steps:**
1. `kb.py export --format` for the bots in use (Hermes, Grok system prompt), all from `build_context`.
2. A test that every format contains every active rule. This is the one-source-of-truth check.

## Stage 5: knowledge lifecycle

Done in the pull request that adds `skills/knowledge-base/scripts/kb_lifecycle.py`: `record` appends a result to an eval case, `propose` lists moves 1 below and `--write` applies them except removal. Step 2's model call is not built: results are recorded by hand or by another tool, because a run costs quota. When the stage 2 CLI grows `kb.py lifecycle`, it can call this script.

**Exists:** labels Drop / Ready / Needs a case for candidates (PRs #5 to #8). Removal is the owner's decision.

**Gap:** no recorded state after an entry is written; no measurement over time.

**Steps:**
1. States and moves: needs-a-case to ready (recorded evidence), ready to active (baseline test passed), active to demoted (its evals pass without it after a sync), demoted to removed (owner only, never automatic).
2. `kb.py measure <entry>` runs the entry's evals with and without it and writes the result and date into the entry. This calls a model, so it costs quota and is run by hand.
3. `kb.py lifecycle` lists proposed moves; the owner applies them.


## Stage 6: security

Started early: `docs/security.md` (trust boundary) and `kb_trust.py` (manifest, allowlist, pin, OpenSSH signature) cover steps 1 to 3; the hook runs the check and withholds local text when it fails. The content check is still open.

**Exists:** the hook header marks injected text as local; the "No surprises" content rule; hook output capped at 9,500 characters.

**Gap:** a plugin update can change rules or the hook script, and the change reaches the model with no check. Entries are effectively instructions to the model, so they need the same care as code.

**Steps:**
1. A manifest per plugin: SHA-256 of every entry and of the hook script. The hook injects only files that match it; `check_kb.py` fails on a mismatch.
2. An allowlist of trusted sources (repos or authors) for entries; entries from elsewhere are refused.
3. Optional signing of the manifest with `ssh-keygen -Y sign`, which needs no new tool.
4. A content check for entries that ask the model to run commands, open links or send data.


## Order and size

Later option, not a stage: a formal check in Lean of the rule logic (labels, lifecycle moves, trust decision), if lint and unit tests prove too weak.

Each numbered step is one small pull request. Suggested order: 3a, 2, 3b, 4, 5, 6. Steps that call a model (stage 5 `measure`, any new E2E run) wait for the owner's yes because they use quota.
