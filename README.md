# skill-knowledge-base

Local knowledge layer for upstream Claude skills, kept separate so the originals stay syncable.

> **Status: beta.** The rules and steps here are still being tested and may change. The rules hook passed its unit tests, a simulated model test and the real Claude Code test, `tests/e2e/run_e2e.sh` (6 passed, 0 failed, 2026-12-21); see [docs/baseline.md](docs/baseline.md) for what that proves and what it does not. CI runs the unit tests and `check_kb.py` on every pull request. The entry format is fixed as format 1, with a compatibility policy, in [docs/entry-format.md](docs/entry-format.md); [docs/migration.md](docs/migration.md) moves an older knowledge base to it, and [CHANGELOG.md](CHANGELOG.md) lists what changed. The work-plugins fork uses the two-folder layout since its PR #19; its entries are still ranked Needs a case.

Draft, 20 December 2026; two-folder layout and rules hook added 21 December 2026.

This guide applies to every `knowledge-base/` folder that sits beside an upstream skill. Several of its ideas come from Anthropic's skill-creator skill: Interview and Research, Progressive Disclosure, test cases run against a baseline, "Explain the why", and the Principle of Lack of Surprise. Each borrowed idea is credited where it appears below.

## Why a knowledge base

Upstream skills are not edited, not even with pointer lines, so the monthly sync can copy them again without conflicts. Every local addition lives in `knowledge-base/`.

Every word in the knowledge base uses up model context when its file is opened, and it can contradict the upstream version. So it holds only knowledge that is missing from the upstream version and has been shown to improve results.

## Why `knowledge-base/` and not `references/`

Why `references/` does not work:

- Upstream skills already use `references/` and `scripts/`. A sync copies the upstream skill folder again, so local files there could be overwritten or collide with upstream files of the same name.

Why `knowledge-base/` fits better:

- **Ownership is visible at a glance.** Upstream skills never ship a `knowledge-base/` folder, so everything in it is local and everything else belongs to the upstream version. The hook says this to the model too, so it can tell local text from upstream text.
- **Machines only need to recognise one folder name.** The sync script knows which folder to leave alone, and CI knows which folder to check against the rules below.

## Two folders: `rules/` and `my-reference/`

```
<skill>/
  SKILL.md                 upstream, never edited
  references/              upstream
  knowledge-base/          local
    rules/                 applied every time the skill runs
    my-reference/          read only when its situation applies
```

- **`rules/`** holds what must hold on every run: a fix for an upstream line that is wrong, or the user's own convention for the skill's output. A rule that goes against an upstream line copies that line exactly into its `overrides:` field. The model then sees which line the rule replaces, and `check_kb.py` marks the rule stale when upstream drops or rewords that line.
- **`my-reference/`** holds knowledge that is useful only in some situations: added background, worked examples, gaps upstream leaves. Each file starts with a "Read when ..." line.

Why two folders: an entry that can contradict upstream must reach the model every time, or the model sees two truths and has to guess. In a simulated test (2026-12-21) a model that found an overriding rule only as a file, with nothing telling it the file wins, kept the upstream instruction. Everything else should cost tokens only when it is needed.

`my-reference/` is named so it cannot be confused with an upstream `references/` folder.

## Delivery per runtime

The content lives in one place, the skill's `knowledge-base/`. Only the way it reaches the model differs.

| Runtime | Rules | `my-reference/` |
|---|---|---|
| Claude Code, or another harness with hooks | Hook adds them when the skill runs | Hook adds the list of "Read when" lines; the model opens a file when it applies |
| Chat bot or harness without hooks | `kb_export.py` output (`--format text`, or `json` for a bot that builds its own prompt) in the system prompt | Left out, or `--with-index` only if the bot can open files |
| Coding agent that reads `AGENTS.md` | `kb_export.py --format agents-md` section in `AGENTS.md` | `--with-index`, since these agents can open repo files |

**Claude Code hook.** Copy `skills/knowledge-base/scripts/inject_rules.py` and `kb_trust.py` to `<plugin>/hooks/` (`kb.py init` does both), and `templates/hooks.json` to `<plugin>/hooks/hooks.json` with `PLUGIN_NAME` set to the plugin's name. The hook runs on two events, as documented in the Claude Code hooks reference (code.claude.com/docs/en/hooks):

- `PreToolUse` with matcher `Skill`, when Claude invokes the skill;
- `UserPromptExpansion`, when the user types `/plugin:skill`, which bypasses `PreToolUse`.

It returns `hookSpecificOutput.additionalContext`, which Claude Code adds as a system reminder next to the loaded skill. The text opens with a header saying it is local and wins over the upstream lines it names; in the simulated test, a model given the rule without that header followed it but could not tell where it came from. The hook stays silent for every other skill, including `other-plugin:same-name`. Claude sometimes invokes a plugin skill by its short name alone (seen in the real test on 2026-12-22), so the hook also serves a short name when its own plugin has a skill of that name. The limit: if two installed plugins have a skill of the same name, a short-name call reaches both hooks, so the rules of one can reach the other's skill. `kb.py clashes` finds such pairs and suggests a rename. Claude Code shows only a preview of `additionalContext` above 10,000 characters, so `check_kb.py` fails a skill whose hook text passes 9,500.

**System prompt export.** `python3 skills/knowledge-base/scripts/kb_export.py <skill-folder> ...` prints the same text for a bot. A system prompt is read on every message, so it carries rules only by default. Every format comes from the same `knowledge-base/` files: `text` is exactly the hook text, `json` holds the same rules with their `overrides`, `source`, `version` and `status`, and `agents-md` is a Markdown section for an `AGENTS.md` file. Write an export with `--out FILE`; `--check FILE` fails when the file no longer matches the entries, so a CI step can catch an export that was not regenerated. When a trust file is set up, the export runs the same trust check as the hook and refuses to export a plugin that fails it (see [docs/security.md](docs/security.md#set-up-the-trust-file) for the file's format).

## What this repo contains

This repo holds the guide and tools, not a knowledge base itself. The `knowledge-base/` folders (with their `evals/` test cases), `registry.json` and `REGISTRY.md` mentioned below live in the plugin repo that uses this pattern, for example the knowledge-work-plugins fork.

- `README.md`: this guide.
- `TEMPLATE.md`: the templates for a rule and a reference entry.
- `skills/knowledge-base/`: a skill that applies this guide. It writes one entry, scans a skill for knowledge candidates, extracts knowledge from material the user points to, checks existing files, or exports a skill's rules for a bot.
- `skills/knowledge-base/scripts/kb.py`: one command for init, migrate, validate, export and sync (see "Command line").
- `skills/knowledge-base/scripts/check_kb.py`: the checker for the rules a machine can check.
- `skills/knowledge-base/scripts/inject_rules.py`: the Claude Code hook.
- `skills/knowledge-base/scripts/kb_export.py`: the system-prompt export.
- `skills/knowledge-base/scripts/kb_trust.py`: the trust check (manifest, allowlist, pin, signature); see `docs/security.md`.
- `templates/hooks.json`: the hook configuration to copy into a plugin.
- `tests/`: unit tests for the scripts, and `tests/e2e/`, a real Claude Code test with a small test plugin.
- `docs/baseline.md`: the results measured so far.
- `docs/security.md`: the trust boundary for entries and hooks.
- `docs/entry-format.md`: entry format 1 and the compatibility policy.
- `docs/migration.md`: moving an older knowledge base to format 1.
- `CHANGELOG.md`: what changed in each version.
- `.github/workflows/checks.yml`: CI for the unit tests and `check_kb.py`.

## Install

This repo is a Claude Code plugin with its own marketplace:

```
/plugin install skill-knowledge-base --marketplace jonatansetiabayupermana01-eng/skill-knowledge-base
```

The skill is then called `skill-knowledge-base:knowledge-base`. Claude Code puts the plugin name in front of every plugin skill, so it does not clash with other skills named `knowledge-base`, such as `desktop-commander:knowledge-base`. Install it as a plugin rather than copying the folder into `~/.claude/skills/`, where it would have no prefix. Its description also says it is not for building a general notes knowledge base, so Claude can tell the two apart.

This plugin does not carry the rules hook itself: the hook reads `${CLAUDE_PLUGIN_ROOT}/skills`, so it belongs in the plugin that owns the skills.

**Command line tools.** The scripts below (`kb.py`, `check_kb.py`, `kb_registry.py`, `kb_lifecycle.py`, `kb_trust.py`, `kb_export.py`) are separate from the plugin install. They need Python 3.11 or later and nothing else; there is no package to install. Clone this repo and run them from its root:

```
git clone https://github.com/jonatansetiabayupermana01-eng/skill-knowledge-base.git
cd skill-knowledge-base
python3 skills/knowledge-base/scripts/kb.py --help
```

Every command in this README is written for that folder. `docs/migration.md` writes them as `python3 kb.py`, run from `skills/knowledge-base/scripts/`. To use the trust check, write the trust file first; its format is in [docs/security.md](docs/security.md#set-up-the-trust-file).

## Command line

`skills/knowledge-base/scripts/kb.py` wraps the scripts in one command. Python 3 standard library only.

| Command | What it does |
|---|---|
| `kb.py init PLUGIN_DIR --skill NAME` | Copies the hook script and `hooks.json` (with the plugin's name) into the plugin, and makes empty `rules/` and `my-reference/` folders for each named skill. Existing files are kept. |
| `kb.py migrate KB_DIR [--write]` | Splits flat `knowledge-base/*.md` files into one entry per `##` section, `CORRECTION` entries to `rules/`, the rest to `my-reference/`, and adds the schema fields to older two-folder entries. Values it cannot know (the exact `overrides:` line, `read_when`) are written as `TODO`, which `validate` fails until filled in. |
| `kb.py validate PATH ...` | Runs `check_kb.py`. |
| `kb.py export SKILL_DIR ... [--format text\|json\|agents-md] [--with-index] [--out F \| --check F]` | Runs `kb_export.py`. |
| `kb.py clashes [PATH ...]` | Lists skills with the same short name in two or more plugins under the paths (default: the installed plugins in `~/.claude/plugins/cache`). It fails when one of them has a `knowledge-base/`, because a short-name call would give its rules to the other skill too, and suggests a rename for each (`plugin:skill` to `plugin-skill`, the folder and the `name:` line in its SKILL.md). Pairs without a knowledge base are listed as notes. It renames nothing. |
| `kb.py sync UPSTREAM_SKILL LOCAL_SKILL [--write]` | Copies a new upstream version of a skill over the local one, adding, changing and removing upstream files but never touching `knowledge-base/`, then validates, so a stale rule shows at once. Getting the upstream folder (for example with `git clone`) is left to the caller. |

`migrate` and `sync` only print what they would do until `--write` is given.

## Terms

- **Upstream version:** SKILL.md and its companion files, copied unchanged from the source commit the plugin repo pins.
- **Entry:** one file in `knowledge-base/rules/` or `knowledge-base/my-reference/`.
- **Rule:** an entry in `rules/`, applied every time the skill runs.
- **Reference entry:** an entry in `my-reference/`, read when its "Read when" situation applies.
- **Test case:** a realistic prompt, the kind a real user would type, with pass criteria that can be checked.
- **Candidate:** a possible entry found by a scan or an extract. It is not an entry until it passes the steps below.

## How to write an entry

The steps run in order. If a step fails, stop there and do not write the entry.

### 1. Interview

From skill-creator's "Interview and Research" step. Answer these four questions in writing before writing anything else:

1. What is missing or wrong in the upstream version?
2. What real case triggered it? For example a prompt, a wrong output, or a failing test.
3. In what situation does the model need this entry?
4. How will we know the entry works?

Why: without a real case, an entry is only a preference. Such entries are hard to test and hard to remove later.

The one exception is the user's own stated convention for the skill's output, such as how example code is written. The user stating it is the evidence; it becomes a rule with `source: user` and is tested for compliance (step 5). A preference the model infers by itself is not a convention.

### 2. Check the upstream version

Search the upstream SKILL.md and all its companion files, and note which parts you checked. If the case is already covered, do not write the entry. If it goes against an upstream line, the entry is a rule that quotes that line in `overrides:`.

Why: repeated content makes the model read the same thing twice, and two slightly different wordings can confuse it.

### 3. Write test cases first

Write two to three test cases before writing the entry. Save each one as `knowledge-base/evals/<id>.json` in the skill's knowledge base, in the format of `skills/knowledge-base/scripts/eval.schema.json` (see the eval case template in `TEMPLATE.md`): the exact prompt, the pass criteria, the model and the number of runs. This is the only test case format the tools read; `check_kb.py` fails any `.md` file inside `evals/`, so skill-creator's folder format (`prompt.md`, `case.yaml`) does not go there. Skill-creator likewise waits to write test prompts until the interview is done.

Why: test cases written afterwards tend to be shaped so that the entry passes.

### 4. Write the entry

Pick the folder (see "Two folders"), use `TEMPLATE.md`, and follow the content rules below.

### 5. Test against a baseline

From skill-creator's with-skill and baseline runs.

- Run each test case twice: once without the entry and once with it. Run them at the same time so the conditions match.
- Grade each run against the case's `pass_criteria`, by hand or with your own grader; nothing in this repo calls a model. Two graders are better still.
- Record each arm's result in the case file: `python3 skills/knowledge-base/scripts/kb_lifecycle.py record <skill>/knowledge-base/evals/<id>.json --arm without|with --passed N --runs N`.
- The entry is accepted if at least one test case fails without the entry and passes with it, and no other test case starts failing.
- If results do not improve, fix the entry and test again. If they still do not improve, reject the entry.
- A `source: user` rule is tested for compliance: one prompt in its scope must follow the rule with it, and one prompt outside its scope must not change.

Why: without a baseline, there is no way to tell whether results improved because of the entry or by chance.

### 6. Record it in the registry

List the id of each test case from step 3 in the entry's `evidence:` (the file name without `.json`). `python3 skills/knowledge-base/scripts/kb_lifecycle.py propose <plugin>/skills/*` then proposes the entry's `status` from the recorded results (see "During the monthly sync"). Then regenerate the registry and commit it with the entry:

```
python3 skills/knowledge-base/scripts/kb_registry.py build <plugin>/skills/* --out <plugin>/registry.json --markdown <plugin>/REGISTRY.md
```

The registry is generated from the entries' frontmatter, never edited by hand. It records each entry's version, status, last check and a hash of its content and of each eval case, so its git history is the record of every change.

Why: during the monthly sync, this registry is used to check whether each entry is still needed, and a fixed test case means a rerun uses the same settings.

## Scan and extract

Two modes of the skill help find knowledge before any entry is written.

- **Scan** reads one skill and lists what could be added to its knowledge base: gaps in the upstream version, failures seen in local use, and problems in existing knowledge-base files.
- **Extract** reads material the user points to, such as an old fork version of the skill, a local-rules file or the owner's notes, and pulls out the pieces that belong in the knowledge base, drafted in the template for their folder.

Rules for both:

1. **They write nothing in the skill.** No file in the skill folder or its `knowledge-base/` is created, changed or deleted. Results go in the reply, or in a file outside the skill if the user asks.
2. **They read only what they were given:** the skill folder and the sources the user names. No fetching of web pages, other repos or other skills.
3. **Upstream is checked first.** Content the upstream version already covers in full, in any wording, is dropped. Partly covered content stays a candidate that holds only the missing part and names the upstream section that covers the rest.
4. **Evidence is never invented.** Evidence is recorded only if the failure already happened and is written down: notes, a failing test, a past correction, or a worked case in a file the user pointed to. A convention the user stated in the material also counts, for a `source: user` rule. A failure the model reproduces by itself is not recorded evidence; the reproduction is attached for the user to confirm.
5. **Every candidate names its folder:** `rules/` when it goes against an upstream line (quoted exactly) or is a convention the user stated, `my-reference/` otherwise.
6. **Every candidate gets exactly one label,** checked in this order: Drop (covered upstream, a copy of upstream text, or belongs to another skill, even with evidence; or taste only, meaning a preference with no recorded or reproduced failure behind it that the user never stated as their convention), then Ready (recorded evidence), then Needs a case (the default, including reproduction only or no evidence).
7. **Candidates are not entries.** Each one still goes through the interview, test cases and baseline test in "How to write an entry".

Extract also sorts each piece of the source as Duplicate, Partial (only the missing part goes on), Conflict (a `rules/` candidate), New, or Out of scope, and reports how many pieces fell into each group.

Why: both modes make it easy to see what might be worth adding, but a list of ideas is not evidence. Keeping them read-only stops unproven content from reaching the knowledge base.

## Content rules

1. **Only what the upstream version lacks.** No copies of the old fork version, no `name` or `description` header, no paragraphs that repeat the upstream version. A skill header in an ordinary file can make it look like a skill, and an old copy makes the model read two competing guides.
2. **One entry, one thing.** Small entries are easier to test, read and remove.
3. **Explain the why; do not just give orders.** From skill-creator's "Explain the why". A model that understands the reason can apply the rule to cases that are not identical.
4. **Name what a rule overrides.** A rule that goes against upstream copies the upstream line into `overrides:` and says in its text to ignore that line. Without this, the model cannot tell which one to follow.
5. **Limited size.** At most 150 words per rule, because rules are added on every run, and 300 words per reference entry. The hook text for one skill stays under 9,500 characters.
6. **No surprises.** From skill-creator's "Principle of Lack of Surprise". An entry must not add behaviour outside the skill's purpose, such as running commands, opening sites or sending data. Users install a skill for what its description promises.
7. **Use the upstream terms,** so the model does not think they are two different things.

## Progressive loading

From skill-creator's "Progressive Disclosure". The model reads the skill description always, SKILL.md when the skill is used, rules when the skill is used, and reference entries only when relevant.

- A reference entry's "Read when" line names a narrow situation. It must not say "always", "every time" or "before answering"; an entry that must always apply is a rule.
- The hook lists the "Read when" lines, not the files' contents, so unused reference entries cost one line each.

## Automatic checks in CI

`check_kb.py` fails when:

- A `.md` file sits directly in `knowledge-base/` or in any folder other than `rules/` and `my-reference/`. `evals/` holds only `.json` test cases, which `kb_registry.py check` validates.
- A file has a `name` or `description` header.
- A rule is over 150 words or a reference entry over 300.
- A rule has no frontmatter, a `source` other than `case` or `user`, no **Evidence:** line (`case`) or no **Stated by:** line (`user`).
- A rule's `overrides:` line no longer exists in the skill's upstream files (stale).
- A reference entry has no "Read when" line, or that line forces loading.
- A reference entry is a correction of upstream; it belongs in `rules/`.
- The hook text for one skill passes 9,500 characters.
- An entry's frontmatter does not match `skills/knowledge-base/scripts/entry.schema.json` (wrong or unknown field, missing `source` on a rule, missing `read_when` on a reference, `status: active` without `evidence`, `kind` not matching the folder). Entries with no `kind:` field yet only get a warning.
- Two rules of one skill override the same upstream line.

`kb_registry.py check` fails when:

- An entry is missing from the registry, or the registry lists a file that is gone, or any field differs (run `build`).
- An entry's content changed but its `version` did not go up, or it went up by more than one. Changes to `status`, `evidence`, `verified` and `upstream_commit` need no new version.
- An eval case is not valid JSON or does not match `eval.schema.json`, or a `status: active` entry names an eval id with no case file.

Why: rules that no machine checks get broken over time without anyone noticing.

## During the monthly sync

- `check_kb.py` runs on the new upstream version. A stale rule means upstream changed the line it overrides: the rule may no longer be needed, or needs a new `overrides:` line.
- `kb_registry.py stale <skills> --upstream-commit <new upstream SHA>` lists entries to look at: `stale-line` (overridden line gone), `stale-verify` (never verified, verified over 90 days ago, or against an older upstream commit) and `obsolete` (`status: demoted`). After checking an entry, set `verified` and `upstream_commit` and rebuild the registry.
- Each entry's test cases are run again against the new upstream version without the entry. Record each run with `kb_lifecycle.py record <skill>/knowledge-base/evals/<id>.json --arm with|without --passed N --runs N --upstream-commit <SHA>`.
- `kb_lifecycle.py propose <skills>` reads the newest results and lists status moves: `needs-a-case` to `ready` (every evidence id has a case file), `ready` to `active` (passes with the entry at least 80% of runs and does worse without it), `active` to `demoted` (passes without it), `demoted` back to `active` (fails again without it), and `demoted` to removal. An `active` entry that fails even with it is flagged for review.
- `propose --write` changes only the `status:` lines, so each move is a diff to review; then rebuild the registry. It never deletes a file: removal is always the owner's step.
- No entry is removed or changed automatically. The repo owner decides.

Why: an entry that was once needed may stop being needed once the upstream version improves, and then it only uses up context.

## Loading test

Run `bash tests/e2e/run_e2e.sh` on a machine where Claude Code is signed in, whenever the hook changes. It installs nothing: it loads the test plugin in `tests/e2e/plugin/` with `--plugin-dir` and runs six short sessions. It passes when:

- the skill with a rule uses plotly with the hook on (three runs, one of them a typed `/kbtest:kbtest-plot`);
- the same prompts use matplotlib, the upstream instruction, with the hook off;
- the hook adds nothing for the other skill.

Why: a test that hands the rule to the model directly only shows the text works, not that Claude Code delivers it.

## Moving an existing flat knowledge base

The step-by-step guide is [docs/migration.md](docs/migration.md). In short, a plugin repo that still has files directly in `knowledge-base/` and pointer lines in patches moves each file. `kb.py migrate` does the first two steps and marks what it cannot fill in as `TODO`:

- an entry marked `CORRECTION`, or one that must hold on every run, goes to `rules/`, with its `Replaces:` line turned into an exact `overrides:` line and a `source`;
- every other entry goes to `my-reference/`, with its pointer line's situation as its "Read when" line;
- the pointer-line patches are dropped and the hook is added.

## Not allowed

- Copying the old fork version into the knowledge base.
- Entries without a real case or without test cases. A `source: user` rule needs no failing case, but still needs a compliance test.
- Changing the upstream SKILL.md, including pointer lines.
- Adding personal data, credentials, or content that must not be shared.
