---
name: knowledge-base
description: Add, scan for, or check entries in the knowledge-base/ folder of another Claude skill, the local layer beside its unmodified upstream SKILL.md. Use whenever someone wants to add a local rule, example or correction to an upstream skill, fix a skill without editing its SKILL.md, find what knowledge could be added to a skill, extract knowledge from an old skill version or notes, or audit knowledge-base files ("tambah aturan lokal", "koreksi skill upstream"). Not for building a general notes or docs knowledge base. Refuses entries without a real failing case.
---

# Knowledge base (beta)

This skill applies the guide in the skill-knowledge-base repo README. Its one aim: an entry goes in only if it holds knowledge the upstream skill lacks and has been shown to improve results. Every word in a knowledge base uses up context and can contradict the upstream version, so an unproven entry is better left out.

Pick the mode from the request:

- **Write an entry:** the user has a specific rule, example or correction to add. Follow "Writing an entry".
- **Scan:** the user asks what could be added to a skill, or wants its knowledge base reviewed. Follow "Scanning a skill".
- **Extract:** the user points to material (an old fork version of the skill, a local-rules file, their own notes or document) and asks what knowledge in it should go into the skill. Follow "Extracting knowledge".
- **Check:** the user only wants existing files checked. Run `scripts/check_kb.py` and report each file, the rule it breaks and the fix.

## Writing an entry

Work through the steps in order. If a step fails, stop, say which step and why, and do not write the entry.

### 1. Interview

From skill-creator's "Interview and Research" step. Make sure these four questions are answered, from the user's message or by asking one at a time:

1. What is missing or wrong in the upstream version?
2. What real case triggered it: a typed prompt, a wrong output, or a failing test?
3. When does the model need to open this entry?
4. How will we know the entry works?

A real case is something that already happened and can be repeated. "To make it more complete", "best practice", or a case you invent yourself is not a real case. Without a real case, decline politely: explain that an entry without a case cannot be tested and is hard to remove later, then ask for an example of the failure. Do not write a "temporary" draft.

### 2. Check the upstream version

Read the upstream SKILL.md and its companion files (`references/`, `scripts/`, examples). Search for the case's keywords. Write down which sections you checked and what they say.

- Fully covered: do not write the entry. Point to the section.
- Partly covered: the entry holds only the gap, and names the section that already exists.
- The upstream version is wrong: the entry becomes a `CORRECTION` (step 4).

### 3. Write test cases first

Before the entry, write 2 to 3 test cases in skill-creator's case folder format (`evals/<case-name>/prompt.md`, `case.yaml`, `graders/`). At least one must repeat the triggering case and should fail without the entry. Add one near-topic test case whose result should not change, to catch damage. Skill-creator likewise waits to write test prompts until the interview is done; test cases written afterwards tend to be shaped so the entry passes.

### 4. Write the entry

Use this shape (the same as `TEMPLATE.md` in the skill-knowledge-base repo):

```markdown
## <Short title>

**Type:** rule | example | CORRECTION
**Replaces:** <upstream file> > <section heading>   (CORRECTION only)

**Rule:** <one to three sentences>
**Reason:** <what is missing or wrong upstream, and why it matters>
**Trigger case:** <prompt, wrong output, or failing test>
**Evidence:** <numbers, an example, or the name of a test case in evals/>
```

- One entry, one thing. At most 300 words per file.
- No `name` or `description` header, and no copies of upstream text or of the old fork version.
- Explain the why, not just the order (skill-creator's "Explain the why"), so the model can apply it to similar cases.
- `CORRECTION`: name the replaced file and section heading exactly as they appear upstream, explain why it is wrong, and give numbers that can be checked.
- Add no behaviour outside the skill's purpose, such as running commands or opening sites (skill-creator's "Principle of Lack of Surprise").
- Use the upstream terms.

### 5. Pointer line

One line for SKILL.md: ``Read `knowledge-base/<file>.md` when <specific situation>.``

Store it as a patch in `patches/` and do not edit SKILL.md in place unless the user asks. The upstream SKILL.md must stay copyable at sync time, and the patch applies the line again.

Do not use "always", "before answering" or "local rules win". Wording like that makes the file load every time, which defeats progressive loading (skill-creator's "Progressive Disclosure"). Make the situation narrow enough that an unrelated prompt does not open the file.

### 6. Test against a baseline

From skill-creator's with-skill and baseline runs. Run each test case twice, without and with the entry, at the same time (with subagents if available). Grade each grader with evidence. Accept the entry if at least one test case fails without it and passes with it, and none starts failing. If it does not improve, fix it once and test again; if it still does not, reject it.

If the test cannot be run, say so plainly and mark the entry "not yet tested". Do not claim the entry works without test results.

### 7. Check and record

Run `python3 scripts/check_kb.py <skill-folder>` from this skill's folder. The checker reads pointer lines from SKILL.md or from patches in `patches/`. Fix every FAIL. Then prepare one registry line for `MAINTENANCE.md`: skill, file, reason, test cases, result, date.

### What to hand over

1. The interview answers and the upstream check, briefly.
2. The test cases.
3. The entry and the pointer line.
4. The baseline test result, or the status "not yet tested".
5. The registry line.

## Rules for scan and extract

Both modes only propose. They exist to make the knowledge visible, not to skip the steps in "Writing an entry".

- **Write nothing in the skill.** Do not create, edit, move or delete any file in the skill folder or its `knowledge-base/`. Give the result in your reply. If the user asks for a file, write it outside the skill folder, where they say.
- **Read only what you were given.** The skill folder, plus the sources the user names. Do not fetch web pages, other repos or other skills on your own; if a source would help, name it and ask.
- **Check upstream first.** Before listing anything, search the upstream SKILL.md and companion files. Fully covered content is not a candidate, and only full coverage counts as "covered upstream" in the labels below. Partly covered content stays a candidate, as in step 2 of "Writing an entry": keep only the part upstream lacks, name the upstream section that covers the rest, and rank it on evidence for the missing part alone.
- **Never invent evidence.** Evidence is recorded only if the user already hit the failure and it is written down: their notes, a failing test, a past correction, or a worked case in a local file they pointed to. A failure you reproduce yourself during the scan is not recorded evidence. Attach your reproduction so the user can confirm it happens in real use.
- **Rank every candidate with exactly one label.** Check the labels in this order and give the first that applies:
  1. **Drop** if it is already covered upstream, a copy of upstream text, or belongs to another skill. This holds even when the candidate has recorded or reproduced evidence, because evidence does not make covered, copied or misplaced content worth adding to this skill. Also drop it if it is taste only: a style preference with no recorded or reproduced failure behind it. A preference that comes with such a failure is not taste only, because the evidence is about the failure; rank it with the next two labels.
  2. **Ready** if it is not dropped and has recorded evidence.
  3. **Needs a case** otherwise. This is the default: a candidate with only your reproduction, or with no evidence at all, gets this label.
- **Say what happens next.** Every candidate still goes through the interview, test cases and baseline test before it becomes an entry. End by naming the one candidate to take first, and why.

## Scanning a skill

A scan answers "what knowledge could go into this skill?"

1. Read the upstream SKILL.md and its companion files. Note what the description promises.
2. Look for candidates in three places:
   - **Upstream gaps:** promises in the description that the body does not cover, or covers only in general terms; code or advice in the body that looks wrong.
   - **Local usage:** the user's notes, failing tests, past corrections and existing local-rules files that show where the skill went wrong.
   - **Existing knowledge-base files:** run `scripts/check_kb.py` on them, and look for content that repeats upstream or copies the old fork version.
3. For each candidate give one line: the knowledge, the upstream section it relates to, its source, and its rank. The scan is a list, not a set of drafts.

## Extracting knowledge

Extract answers "which parts of this material belong in the skill's knowledge base?" The source is only what the user points to.

1. Read the upstream SKILL.md and companion files, then the source.
2. Split the source into single pieces of knowledge, one rule, example or fact each.
3. Compare each piece with upstream and sort it:
   - **Duplicate:** upstream says the same, in any wording. Drop.
   - **Partial:** upstream covers part of it. Keep only the missing part as a New or Conflict piece, and name the upstream section that covers the rest.
   - **Conflict:** the source contradicts upstream. A `CORRECTION` candidate; name the upstream file and section heading.
   - **New:** upstream lacks it. A rule or example candidate.
   - **Out of scope:** belongs to another skill, or is taste only (a preference the source ties to no failure). Drop (see the rank rule above). A preference the source ties to a failure is a New or Conflict piece.
4. For each Conflict or New piece, draft a candidate in the entry template. Write the difference in your own words, not a copy of the source. Fill **Trigger case** and **Evidence** only from the source; if it has none, write "none yet" and rank it Needs a case. Keep each draft under 300 words.
5. Report the counts (pieces found, dropped as duplicate, dropped as out of scope, partial, candidates), then the drafts ranked, then the one to take first.
