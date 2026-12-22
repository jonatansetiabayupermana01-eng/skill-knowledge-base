---
name: knowledge-base
description: Add, scan for, check or export entries in the knowledge-base/ folder of another Claude skill, the local layer beside its unmodified upstream SKILL.md. knowledge-base/rules/ holds rules applied on every run (a hook adds them, or a bot's system prompt); knowledge-base/my-reference/ holds reference entries read only when relevant. Use whenever someone wants to add a local rule, example, correction or their own convention to an upstream skill, override an upstream line without editing SKILL.md, find what knowledge could be added to a skill, extract knowledge from an old skill version or notes, audit knowledge-base files, or export a skill's rules for a bot ("tambah aturan lokal", "koreksi skill upstream"). Not for building a general notes or docs knowledge base. Refuses fix entries without a real failing case.
---

# Knowledge base (beta)

This skill applies the guide in the skill-knowledge-base repo README. Its one aim: an entry goes in only if it holds knowledge the upstream skill lacks and has been shown to improve results, or is the user's own stated convention. Every word in a knowledge base uses up context and can contradict the upstream version, so an unproven entry is better left out.

A skill's `knowledge-base/` has two folders:

- `rules/`: applied every time the skill runs. In Claude Code a plugin hook adds them right after the skill loads (`scripts/inject_rules.py`, `templates/hooks.json` in the skill-knowledge-base repo); a bot without hooks gets them in its system prompt through `scripts/kb_export.py`. A rule that goes against an upstream line names that line exactly in `overrides:`, so the model knows the rule wins and the checker can flag the rule when upstream changes.
- `my-reference/`: knowledge read only when its situation applies. Each file has a "Read when ..." line; the hook lists these lines so the model knows the files exist.

Never edit the upstream SKILL.md or add pointer lines to it; the hook replaces pointer lines.

Pick the mode from the request:

- **Write an entry:** the user has a specific rule, example or correction to add. Follow "Writing an entry".
- **Scan:** the user asks what could be added to a skill, or wants its knowledge base reviewed. Follow "Scanning a skill".
- **Extract:** the user points to material (an old fork version of the skill, a local-rules file, their own notes or document) and asks what knowledge in it should go into the skill. Follow "Extracting knowledge".
- **Check:** the user only wants existing files checked. Run `scripts/check_kb.py` and report each file, the rule it breaks and the fix. Also run `python3 scripts/kb.py clashes` (the installed plugins) or `python3 scripts/kb.py clashes <plugin repo>`: when a skill with a knowledge base shares its short name with a skill in another plugin, Claude may call it by the short name and both hooks add their rules. Report each clash with the rename it suggests, and leave the renaming to the user.
- **Export:** the user wants a skill's rules for a runtime without hooks, such as a chat bot. Run `python3 scripts/kb_export.py <skill-folder>` and hand over the text to paste into that runtime's system prompt. Add `--with-index` only if that runtime can open files.

## Writing an entry

Work through the steps in order. If a step fails, stop, say which step and why, and do not write the entry.

### 1. Interview

From skill-creator's "Interview and Research" step. Make sure these four questions are answered, from the user's message or by asking one at a time:

1. What is missing or wrong in the upstream version?
2. What real case triggered it: a typed prompt, a wrong output, or a failing test?
3. When does the model need to open this entry?
4. How will we know the entry works?

A real case is something that already happened and can be repeated. "To make it more complete", "best practice", or a case you invent yourself is not a real case. Without a real case, decline politely: explain that an entry without a case cannot be tested and is hard to remove later, then ask for an example of the failure. Do not write a "temporary" draft.

One exception: the user's own stated convention for the skill's output ("in this skill, write example code like this"). The user stating it is the evidence, so it needs no failing case. It becomes a rule with `source: user`. Record their words and the date; do not add conventions they did not state, and do not turn a preference you inferred into one.

### 2. Check the upstream version

Read the upstream SKILL.md and its companion files (`references/`, `scripts/`, examples). Search for the case's keywords. Write down which sections you checked and what they say.

- Fully covered: do not write the entry. Point to the section.
- Partly covered: the entry holds only the gap, and names the section that already exists.
- The upstream version is wrong, or the user's convention goes against an upstream line: the entry becomes a rule in `rules/` that names that exact line in `overrides:` (step 4).

### 3. Write test cases first

Before the entry, write 2 to 3 test cases, one file each: `knowledge-base/evals/<id>.json` in the skill's knowledge base, following `scripts/eval.schema.json` (`prompt`, `pass_criteria`, `model`, `runs`). This is the only test case format the scripts read; do not use skill-creator's folder format (`prompt.md`, `case.yaml`) there, because `check_kb.py` fails `.md` files in `evals/`. At least one must repeat the triggering case and should fail without the entry. Add one near-topic test case whose result should not change, to catch damage. Skill-creator likewise waits to write test prompts until the interview is done; test cases written afterwards tend to be shaped so the entry passes.

### 4. Write the entry

Pick the folder first:

- `rules/` if the entry goes against an upstream line, or is the user's stated convention that must hold on every run.
- `my-reference/` for everything else.

Rule (`knowledge-base/rules/<topic>.md`, at most 150 words, because it is added on every run):

```markdown
---
kind: rule
version: 1
status: needs-a-case | ready | active | demoted
source: case | user
overrides:            # exact upstream lines; omit if none
  - "<exact upstream line>"
evidence: [<test case id>]   # required when status: active
---
<The rule, firmly, one to three sentences. If it overrides a line:
Ignore the upstream line "<line>"; this rule replaces it.>

**Reason:** <why upstream is wrong, or why the user wants this>
**Evidence:** <failing case, numbers or test name>    (source: case)
**Stated by:** user, <date>                           (source: user)
```

Reference entry (`knowledge-base/my-reference/<topic>.md`, at most 300 words):

```markdown
---
kind: reference
version: 1
status: needs-a-case | ready | active | demoted
read_when: <specific situation>.
---
## <Short title>

**Type:** rule | example
**Rule:** <one to three sentences>
**Reason:** <what is missing upstream, and why it matters>
**Trigger case:** <prompt, wrong output, or failing test>
**Evidence:** <numbers, an example, or the name of a test case in evals/>
```

- Frontmatter follows `scripts/entry.schema.json`. `status`: `needs-a-case` without recorded evidence, `ready` with it, `active` once the baseline test passed (then `evidence` is required). Raise `version` by one on every content change.
- One entry, one thing.
- No `name` or `description` header, and no copies of upstream text or of the old fork version.
- Explain the why, not just the order (skill-creator's "Explain the why"), so the model can apply it to similar cases.
- `overrides:` copies the upstream line character for character, from SKILL.md or another upstream file of the skill. A paraphrase cannot be checked for drift.
- Add no behaviour outside the skill's purpose, such as running commands or opening sites (skill-creator's "Principle of Lack of Surprise").
- Use the upstream terms.

### 5. Delivery

Do not edit SKILL.md and do not write pointer lines. The model learns about the entry in one of two ways:

- **Claude Code or another harness with hooks:** the plugin that owns the skill carries the hook (`hooks/inject_rules.py` and `hooks/hooks.json` from `templates/` in the skill-knowledge-base repo). When the skill runs, the hook adds every `rules/` file and the list of `my-reference/` "Read when" lines. If the plugin has no hook yet, say so and point to the template.
- **A bot without hooks:** export the rules with `scripts/kb_export.py` into its system prompt. Keep `my-reference/` out of a system prompt unless the bot can open files; it costs tokens on every message.

Write the "Read when" line narrowly, so an unrelated prompt does not open the file. Do not use "always", "every time" or "before answering" in it; an entry that must always apply belongs in `rules/`.

### 6. Test against a baseline

From skill-creator's with-skill and baseline runs. Run each test case twice, without and with the entry, at the same time (with subagents if available). Grade each grader with evidence. Accept the entry if at least one test case fails without it and passes with it, and none starts failing. If it does not improve, fix it once and test again; if it still does not, reject it.

A `source: user` rule is tested for compliance instead: one prompt in its scope, without and with the rule, where the output must follow the rule with it; and one prompt outside its scope, where nothing may change.

Record each arm in the case file with `python3 scripts/kb_lifecycle.py record <skill>/knowledge-base/evals/<id>.json --arm without|with --passed N --runs N`, and list the case ids in the entry's `evidence:`. `python3 scripts/kb_lifecycle.py propose <skill-folder>` then proposes the `status` move (`ready`, then `active` once it passes with the entry at least 80% of runs and does worse without it); `--write` changes only the `status:` line.

If the test cannot be run, say so plainly and leave the entry at `needs-a-case` or `ready`. Do not claim the entry works without test results.

### 7. Check and record

Run `python3 scripts/check_kb.py <skill-folder>` from this skill's folder. It checks the folder layout, word limits, the frontmatter against `scripts/entry.schema.json`, rules that override the same upstream line, that every `overrides:` line still exists upstream, the "Read when" lines, and that the hook text for the skill stays under Claude Code's 10,000-character cap. Fix every FAIL. Then rebuild the plugin's registry and check it: `python3 scripts/kb_registry.py build <plugin>/skills/* --out <plugin>/registry.json --markdown <plugin>/REGISTRY.md`, then `python3 scripts/kb_registry.py check <plugin>/skills/* --registry <plugin>/registry.json`. The check also validates every eval case. The registry is generated, never edited by hand.

### What to hand over

1. The interview answers and the upstream check, briefly.
2. The test cases.
3. The entry and its folder (`rules/` or `my-reference/`).
4. The baseline test result as recorded in the eval cases, or "not yet tested".
5. The registry check result.

## Rules for scan and extract

Both modes only propose. They exist to make the knowledge visible, not to skip the steps in "Writing an entry".

- **Write nothing in the skill.** Do not create, edit, move or delete any file in the skill folder or its `knowledge-base/`. Give the result in your reply. If the user asks for a file, write it outside the skill folder, where they say.
- **Read only what you were given.** The skill folder, plus the sources the user names. Do not fetch web pages, other repos or other skills on your own; if a source would help, name it and ask.
- **Check upstream first.** Before listing anything, search the upstream SKILL.md and companion files. Fully covered content is not a candidate, and only full coverage counts as "covered upstream" in the labels below. Partly covered content stays a candidate, as in step 2 of "Writing an entry": keep only the part upstream lacks, name the upstream section that covers the rest, and rank it on evidence for the missing part alone.
- **Never invent evidence.** Evidence is recorded only if the user already hit the failure and it is written down: their notes, a failing test, a past correction, or a worked case in a local file they pointed to. A failure you reproduce yourself during the scan is not recorded evidence. Attach your reproduction so the user can confirm it happens in real use.
- **Name the target folder for every candidate:** `rules/` when it goes against an upstream line (quote that line exactly) or is a convention the user stated, `my-reference/` otherwise.
- **Rank every candidate with exactly one label.** Check the labels in this order and give the first that applies:
  1. **Drop** if it is already covered upstream, a copy of upstream text, or belongs to another skill. This holds even when the candidate has recorded or reproduced evidence, because evidence does not make covered, copied or misplaced content worth adding to this skill. Also drop it if it is taste only: a style preference with no recorded or reproduced failure behind it, that the user never stated as their convention. A preference that comes with such a failure is not taste only, because the evidence is about the failure; rank it with the next two labels. A convention the user stated in the material counts as recorded evidence for a `source: user` rule.
  2. **Ready** if it is not dropped and has recorded evidence.
  3. **Needs a case** otherwise. This is the default: a candidate with only your reproduction, or with no evidence at all, gets this label.
- **Say what happens next.** Every candidate still goes through the interview, test cases and baseline test before it becomes an entry. End by naming the one candidate to take first, and why.

## Scanning a skill

A scan answers "what knowledge could go into this skill?"

1. Read the upstream SKILL.md and its companion files. Note what the description promises.
2. Look for candidates in three places:
   - **Upstream gaps:** promises in the description that the body does not cover, or covers only in general terms; code or advice in the body that looks wrong.
   - **Local usage:** the user's notes, failing tests, past corrections and existing local-rules files that show where the skill went wrong.
   - **Existing knowledge-base files:** run `scripts/check_kb.py` on them (and `scripts/kb_registry.py check` if the plugin has a `registry.json`, which also validates the eval cases in `knowledge-base/evals/`), and look for content that repeats upstream or copies the old fork version. Files sitting directly in `knowledge-base/` belong in `rules/` or `my-reference/`; say which.
3. For each candidate give one line: the knowledge, the upstream section it relates to, its source, its target folder and its rank. The scan is a list, not a set of drafts.

## Extracting knowledge

Extract answers "which parts of this material belong in the skill's knowledge base?" The source is only what the user points to.

1. Read the upstream SKILL.md and companion files, then the source.
2. Split the source into single pieces of knowledge, one rule, example or fact each.
3. Compare each piece with upstream and sort it:
   - **Duplicate:** upstream says the same, in any wording. Drop.
   - **Partial:** upstream covers part of it. Keep only the missing part as a New or Conflict piece, and name the upstream section that covers the rest.
   - **Conflict:** the source contradicts upstream. A `rules/` candidate; quote the exact upstream line it overrides.
   - **New:** upstream lacks it. A `my-reference/` candidate, or a `rules/` candidate when it is a convention the user stated.
   - **Out of scope:** belongs to another skill, or is taste only (a preference the source ties to no failure). Drop (see the rank rule above). A preference the source ties to a failure is a New or Conflict piece.
4. For each Conflict or New piece, draft a candidate in the template for its folder. Write the difference in your own words, not a copy of the source. Fill **Trigger case** and **Evidence** only from the source; if it has none, write "none yet" and rank it Needs a case. Keep each draft under 300 words.
5. Report the counts (pieces found, dropped as duplicate, dropped as out of scope, partial, candidates), then the drafts ranked, then the one to take first.
