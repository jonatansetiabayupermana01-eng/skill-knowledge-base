# skill-knowledge-base

Local knowledge layer for upstream Claude skills, kept separate so the originals stay syncable.

> **Status: beta.** The rules and steps here are still being tested and may change. Loading of knowledge-base files by Claude Code has not been fully tested. In the knowledge-work-plugins fork, the 35 old local-rules files were filtered against this guide on 2026-12-21 (fork PR #17): 58 of 60 knowledge-base files pass `check_kb.py`, and the carried-over entries are still ranked Needs a case.

Draft, 20 December 2026.

This guide applies to every `knowledge-base/` folder that sits beside an upstream skill. Several of its ideas come from Anthropic's skill-creator skill: Interview and Research, Progressive Disclosure, test cases run against a baseline, "Explain the why", and the Principle of Lack of Surprise. Each borrowed idea is credited where it appears below.

## Why a knowledge base

Upstream skills are not edited, so the monthly sync can copy them again without conflicts. Every local addition lives in `knowledge-base/`.

Every word in the knowledge base uses up model context when its file is opened, and it can contradict the upstream version. So it holds only knowledge that is missing from the upstream version and has been shown to improve results.

## Why `knowledge-base/` and not `references/`

The `references/` pattern from skill-creator is still used; only the name differs.

Why `references/` does not work:

- Upstream skills already use `references/` and `scripts/`. A sync copies the upstream skill folder again, so local files there could be overwritten or collide with upstream files of the same name.

Why `knowledge-base/` fits better:

- **The name says what is inside.** In an upstream skill, `references/` holds the skill author's reference documents. `knowledge-base/` holds the repo owner's local knowledge: rules, examples and corrections drawn from real cases.
- **Ownership is visible at a glance.** Everything in `knowledge-base/` is local; everything else belongs to the upstream version. No file has to be opened to know what may be changed.
- **Machines only need to recognise one folder name.** The sync script knows which folder to leave alone, and CI knows which folder to check against the rules below.

Loading works the same way as `references/`: a file is opened only through a pointer line that says when to read it.

## What this repo contains

This repo holds the guide and tools, not a knowledge base itself. The `knowledge-base/`, `evals/` and `evaluations/` folders, `MAINTENANCE.md` and `metadata/upstream-lock.json` mentioned below live in the plugin repo that uses this pattern, for example the knowledge-work-plugins fork.

- `README.md`: this guide.
- `TEMPLATE.md`: the entry template.
- `skills/knowledge-base/`: a skill that applies this guide. It writes one entry, scans a skill for knowledge candidates, extracts knowledge from material the user points to, or checks existing knowledge-base files. An earlier version of its entry mode was tested against a baseline on three cases in PR #1; those test cases were later removed from this repo.
- `skills/knowledge-base/scripts/check_kb.py`: a checker for the rules a machine can check in knowledge-base files.
- `tests/`: unit tests for the checker.

## Install

This repo is a Claude Code plugin with its own marketplace:

```
/plugin install skill-knowledge-base --marketplace jonatansetiabayupermana01-eng/skill-knowledge-base
```

The skill is then called `skill-knowledge-base:knowledge-base`. Claude Code puts the plugin name in front of every plugin skill, so it does not clash with other skills named `knowledge-base`, such as `desktop-commander:knowledge-base`. Install it as a plugin rather than copying the folder into `~/.claude/skills/`, where it would have no prefix. Its description also says it is not for building a general notes knowledge base, so Claude can tell the two apart.

## Terms

- **Upstream version:** SKILL.md and its companion files, copied unchanged from the source commit pinned in `metadata/upstream-lock.json`.
- **Entry:** one rule, example or correction in the knowledge base.
- **Pointer line:** one line in SKILL.md that names a knowledge-base file and says when to open it.
- **Test case:** a realistic prompt, the kind a real user would type, with pass criteria that can be checked.
- **Candidate:** a possible entry found by a scan or an extract. It is not an entry until it passes the steps below.

## How to write an entry

The steps run in order. If a step fails, stop there and do not write the entry.

### 1. Interview

From skill-creator's "Interview and Research" step. Answer these four questions in writing before writing anything else:

1. What is missing or wrong in the upstream version?
2. What real case triggered it? For example a prompt, a wrong output, or a failing test.
3. In what situation does the model need to open this entry?
4. How will we know the entry works?

Why: without a real case, an entry is only a preference. Such entries are hard to test and hard to remove later.

### 2. Check the upstream version

Search the upstream SKILL.md and all its companion files, and note which parts you checked. If the case is already covered, do not write the entry.

Why: repeated content makes the model read the same thing twice, and two slightly different wordings can confuse it.

### 3. Write test cases first

Write two to three test cases before writing the entry. Save each one in `evals/` in skill-creator's test case format, so it can be run with the same tools. Skill-creator likewise waits to write test prompts until the interview is done.

Why: test cases written afterwards tend to be shaped so that the entry passes.

### 4. Write the entry

Follow the content rules below.

### 5. Test against a baseline

From skill-creator's with-skill and baseline runs.

- Run each test case twice: once without the entry and once with it. Run them at the same time so the conditions match.
- Grade with the grading tools in `evaluations/`. Two graders are better still.
- The entry is accepted if at least one test case fails without the entry and passes with it, and no other test case starts failing.
- If results do not improve, fix the entry and test again. If they still do not improve, reject the entry.

Why: without a baseline, there is no way to tell whether results improved because of the entry or by chance.

### 6. Record it in the registry

Add the entry to the list in `MAINTENANCE.md`: skill, file, reason, test cases, test result and date.

Why: during the monthly sync, this registry is used to check whether each entry is still needed.

## Scan and extract

Two modes of the skill help find knowledge before any entry is written.

- **Scan** reads one skill and lists what could be added to its knowledge base: gaps in the upstream version, failures seen in local use, and problems in existing knowledge-base files.
- **Extract** reads material the user points to, such as an old fork version of the skill, a local-rules file or the owner's notes, and pulls out the pieces that belong in the knowledge base, drafted in the entry template.

Rules for both:

1. **They write nothing in the skill.** No file in the skill folder or its `knowledge-base/` is created, changed or deleted. Results go in the reply, or in a file outside the skill if the user asks.
2. **They read only what they were given:** the skill folder and the sources the user names. No fetching of web pages, other repos or other skills.
3. **Upstream is checked first.** Content the upstream version already covers in full, in any wording, is dropped. Partly covered content stays a candidate that holds only the missing part and names the upstream section that covers the rest.
4. **Evidence is never invented.** Evidence is recorded only if the failure already happened and is written down: notes, a failing test, a past correction, or a worked case in a file the user pointed to. A failure the model reproduces by itself is not recorded evidence; the reproduction is attached for the user to confirm.
5. **Every candidate gets exactly one label,** checked in this order: Drop (covered upstream, a copy of upstream text, or belongs to another skill, even with evidence; or taste only, meaning a preference with no recorded or reproduced failure behind it), then Ready (recorded evidence), then Needs a case (the default, including reproduction only or no evidence).
6. **Candidates are not entries.** Each one still goes through the interview, test cases and baseline test in "How to write an entry".

Extract also sorts each piece of the source as Duplicate, Partial (only the missing part goes on), Conflict (a CORRECTION candidate), New, or Out of scope, and reports how many pieces fell into each group.

Why: both modes make it easy to see what might be worth adding, but a list of ideas is not evidence. Keeping them read-only stops unproven content from reaching the knowledge base.

## Content rules

1. **Only what the upstream version lacks.** No copies of the old fork version, no `name` or `description` header, no paragraphs that repeat the upstream version. A skill header in an ordinary file can make it look like a skill, and an old copy makes the model read two competing guides.
2. **One entry, one thing.** Each entry has a short title, its rule in one to three sentences, the reason and the triggering case, and evidence in the form of numbers, an example or the name of a test case. Small entries are easier to test, read and remove.
3. **Explain the why; do not just give orders.** From skill-creator's "Explain the why". Write why the rule matters, not just "MUST" or "NEVER". A model that understands the reason can apply the rule to cases that are not identical.
4. **Mark corrections.** An entry that contradicts the upstream version is labelled `CORRECTION`, names the part of the upstream version it replaces (file name and section heading), and explains why the upstream version is wrong. Example: the PyTorch validation-loss formula, where the correct result is 1.4 while the upstream method gives 2.0. Without this label, the model cannot tell which one to follow.
5. **Limited size.** At most 300 words per file. If it is longer, split it by topic, each with its own pointer line. A short file uses only the context it needs.
6. **No surprises.** From skill-creator's "Principle of Lack of Surprise". An entry must not add behaviour outside the skill's purpose, such as running commands, opening sites or sending data. Users install a skill for what its description promises.
7. **Use the upstream terms,** so the model does not think they are two different things.

## Pointer lines and progressive loading

From skill-creator's "Progressive Disclosure". The model reads three layers. The skill description is always read. SKILL.md is read when the skill is used. Knowledge-base files are opened only when relevant.

- One line per file, saying when the file is opened. Example: "Read `knowledge-base/loss.md` when computing validation loss."
- It must not say "read before answering", "always read" or "local rules always win". Wording like that makes every file load every time, so progressive loading means nothing.
- The pointer line is the only change to SKILL.md. Store it as a patch so it is applied again after each sync.

## Automatic checks in CI

A merge is refused if any of these checks fails:

- A knowledge-base file has a `name` or `description` header.
- A file is longer than 300 words.
- A file has no pointer line, or a pointer line points to a file that does not exist.
- A pointer line uses "always" or "before answering".
- A `CORRECTION` entry names a part of the upstream version that does not exist.
- An entry is not recorded in the registry, or has no test case in `evals/`.

Why: rules that no machine checks get broken over time without anyone noticing.

## During the monthly sync

- The draft PR flags entries that may be stale, meaning entries whose upstream part has changed.
- Each entry's test cases are run again against the new upstream version without the entry. If they now pass without it, the entry is proposed for removal.
- A `CORRECTION` entry whose problem has been fixed upstream is proposed for removal.
- No entry is removed or changed automatically. The repo owner decides.

Why: an entry that was once needed may stop being needed once the upstream version improves, and then it only uses up context.

## Loading test

Run this test whenever a pointer line changes:

- Test in real Claude Code, without handing the file contents to the model directly.
- On a relevant test case, the file must actually be opened.
- On an unrelated test case, the file must not be opened.

Why: a quality test that hands the file contents to the model directly only shows that the contents are useful, not that the model will open the file by itself.

## Not allowed

- Copying the old fork version into the knowledge base.
- Entries without a real case or without test cases.
- Changing the upstream SKILL.md beyond pointer lines.
- Adding personal data, credentials, or content that must not be shared.
