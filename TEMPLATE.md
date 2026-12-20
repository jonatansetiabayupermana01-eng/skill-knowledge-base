# Knowledge base entry template

Copy this block for each entry. At most 300 words per file.

```markdown
## <Short title>

<!-- CORRECTION label only for an entry that contradicts the upstream version -->
**Type:** rule | example | CORRECTION
**Replaces:** <upstream file> > <section heading>   <!-- CORRECTION only -->

**Rule:** <one to three sentences>

**Reason:** <what is missing or wrong in the upstream version, and why it matters>

**Trigger case:** <prompt, wrong output, or failing test>

**Evidence:** <numbers, an example, or the name of a test case in evals/>
```

Pointer line in SKILL.md:

```markdown
Read `knowledge-base/<file>.md` when <specific situation>.
```
