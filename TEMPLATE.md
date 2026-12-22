# Knowledge base entry templates

Every entry starts with YAML frontmatter that follows `skills/knowledge-base/scripts/entry.schema.json`. `check_kb.py` checks it. Files written before the schema, without a `kind:` field, still pass with a warning until they are migrated.

Shared fields:

- `kind`: `rule` or `reference`, matching the folder.
- `version`: starts at 1; raise it by one whenever the content changes.
- `status`: `needs-a-case` (no recorded evidence), `ready` (recorded evidence), `active` (passed its baseline test, needs `evidence`), `demoted` (its evals pass without it).
- `evidence`: optional list of test case ids; required when `status: active`.
- `verified`, `upstream_commit`: optional; the date (YYYY-MM-DD) and upstream commit of the last check. `kb_registry.py stale` lists entries where these are missing, too old or behind upstream.

`kb_registry.py check` fails when the content changes but `version` does not go up by one; the other fields above can change without a new version.

Lists can be written as `key: [a, b]` or as `- item` lines under `key:`.

A skill's `knowledge-base/` has two folders. Pick one per entry:

- `rules/`: applied every time the skill runs. Use it when the entry goes against an upstream line, or when it is the user's own stated convention for the skill's output.
- `my-reference/`: read only when its situation applies. Use it for everything else: added knowledge, examples, gaps the upstream version leaves.

## Rule (`knowledge-base/rules/<topic>.md`)

At most 150 words. The whole file is added to context on every run, so keep it short.

```markdown
---
kind: rule
version: 1
status: needs-a-case | ready | active | demoted
source: case | user   # case = a recorded failing case; user = the user's own stated convention
overrides:            # exact upstream lines this rule replaces; omit if none
  - "<exact upstream line>"
evidence: [<test case id>]   # required when status: active
---
<The rule, written firmly, one to three sentences. If it overrides a line, say so:
Ignore the upstream line "<line>"; this rule replaces it.>

**Reason:** <why upstream is wrong or why the user wants this>
**Evidence:** <failing case, numbers or test name>        (source: case)
**Stated by:** user, <date>                               (source: user)
```

`overrides` must copy the upstream line exactly, from SKILL.md or another upstream file of the skill. `check_kb.py` fails the rule as stale when that line is no longer there, and fails two rules of one skill that override the same line.

## Reference entry (`knowledge-base/my-reference/<topic>.md`)

At most 300 words.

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
**Reason:** <what is missing in the upstream version, and why it matters>
**Trigger case:** <prompt, wrong output, or failing test>
**Evidence:** <numbers, an example, or the name of a test case in evals/>
```

`read_when` is required. The hook lists it as "Read when <situation>" so the model knows when to open the file; no pointer line goes into SKILL.md. Older entries keep it as a "Read when ..." line in the body, which still works.

## Eval case (`knowledge-base/evals/<id>.json`)

One file per id in an entry's `evidence:` list. Fixed settings, so a rerun is the same test. Follows `skills/knowledge-base/scripts/eval.schema.json`.

```json
{
  "prompt": "<exact prompt>",
  "pass_criteria": ["<check a run must meet>"],
  "model": "<model id>",
  "runs": 3,
  "results": [
    {"date": "YYYY-MM-DD", "arm": "without", "passed": 0, "runs": 3, "upstream_commit": "<sha>"},
    {"date": "YYYY-MM-DD", "arm": "with", "passed": 3, "runs": 3, "upstream_commit": "<sha>"}
  ]
}
```
