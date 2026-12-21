# Knowledge base entry templates

A skill's `knowledge-base/` has two folders. Pick one per entry:

- `rules/`: applied every time the skill runs. Use it when the entry goes against an upstream line, or when it is the user's own stated convention for the skill's output.
- `my-reference/`: read only when its situation applies. Use it for everything else: added knowledge, examples, gaps the upstream version leaves.

## Rule (`knowledge-base/rules/<topic>.md`)

At most 150 words. The whole file is added to context on every run, so keep it short.

```markdown
---
overrides: "<exact upstream line this rule replaces>"   # one line per overridden line; omit if none
source: case | user   # case = a recorded failing case; user = the user's own stated convention
---
<The rule, written firmly, one to three sentences. If it overrides a line, say so:
Ignore the upstream line "<line>"; this rule replaces it.>

**Reason:** <why upstream is wrong or why the user wants this>
**Evidence:** <failing case, numbers or test name>        (source: case)
**Stated by:** user, <date>                               (source: user)
```

`overrides` must copy the upstream line exactly, from SKILL.md or another upstream file of the skill. `check_kb.py` fails the rule as stale when that line is no longer there.

## Reference entry (`knowledge-base/my-reference/<topic>.md`)

At most 300 words.

```markdown
## <Short title>

Read when <specific situation>.

**Type:** rule | example
**Rule:** <one to three sentences>
**Reason:** <what is missing in the upstream version, and why it matters>
**Trigger case:** <prompt, wrong output, or failing test>
**Evidence:** <numbers, an example, or the name of a test case in evals/>
```

The "Read when" line is required. The hook lists it so the model knows when to open the file; no pointer line goes into SKILL.md.
