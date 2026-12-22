# Entry format 1

This page fixes what a knowledge base may contain, so a knowledge base written today keeps working with later versions of the tools. The machine-readable form is `skills/knowledge-base/scripts/entry.schema.json`; its `$comment` names the format version.

## Layout

```
<skill>/
  SKILL.md                    upstream, never edited
  knowledge-base/
    rules/<topic>.md          kind: rule, applied on every run
    my-reference/<topic>.md   kind: reference, read when its situation applies
    evals/<id>.json           test cases named in evidence: (eval.schema.json)
```

Any other `.md` file in `knowledge-base/` fails `check_kb.py`.

## Fields

Each entry starts with YAML frontmatter in a flat subset: strings, integers and lists of strings. Lists can be `key: [a, b]` or `- item` lines.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `kind` | `rule` or `reference` | yes | Must match the folder |
| `version` | integer, at least 1 | yes | Raised by one on every change to the entry's content |
| `status` | `needs-a-case`, `ready`, `active`, `demoted` | yes | Where the entry stands; `active` needs `evidence` |
| `source` | `case` or `user` | rules | Recorded failing case, or the user's own convention |
| `overrides` | list of strings | no | Exact upstream lines a rule replaces |
| `read_when` | string | references | The situation in which the model opens the entry |
| `evidence` | list of strings | when `active` | Ids of eval cases in `evals/` |
| `verified` | date, `YYYY-MM-DD` | no | Last check against upstream |
| `upstream_commit` | hex string, 7 to 40 characters | no | Upstream commit of that check |

Body limits: 150 words for a rule, 300 for a reference entry, counted without the frontmatter. A rule with `source: case` has an `**Evidence:**` line in its body, and one with `source: user` has a `**Stated by:**` line.

**Older entries.** An entry without `kind:`, written before the schema, is still accepted in format 1: `check_kb.py` warns and the hook reads it as before. A rule then uses `overrides:` and `source:` only, and a reference entry has its "Read when ..." line in the body. `kb.py migrate` adds the fields.

## Compatibility policy

Within format 1, a change to the tools or the schema must not make a valid format 1 entry fail or reach the model differently. So within format 1:

- **Allowed:** new optional fields; new checks that only warn; new commands or flags.
- **Not allowed:** removing or renaming a field; making an optional field required; removing an allowed value; tightening a pattern or a word limit; changing what a field means; dropping support for older entries without `kind:`.

`tests/test_format_v1.py` guards this: it checks that the entries in `tests/fixtures/format-v1/` still pass `check_kb.py` and still reach the model through the hook.

A change that breaks any of this starts **format 2**:
1. A new schema file next to the old one, and the format version in `$comment`.
2. A `kb.py migrate` step that rewrites format 1 entries into format 2.
3. One release in which the tools read both formats.
4. An entry in `CHANGELOG.md` under "Breaking".

## Not covered by the format

These may change in a minor release and are listed in `CHANGELOG.md` when they do:
- the wording of the text the hook adds around the entries;
- the wording of messages from the scripts;
- the registry file's layout (it is generated, never edited by hand).

The command names and flags listed in the README's "Command line" are kept within a major version.
