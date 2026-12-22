# Migration guide

How to bring an existing knowledge base to entry format 1 (see `docs/entry-format.md`). Every command below is in `skills/knowledge-base/scripts/` of a clone of this repo and is written to run from that folder (`cd skills/knowledge-base/scripts`; from the repo root, write `python3 skills/knowledge-base/scripts/kb.py` instead). It uses Python 3's standard library only and changes nothing until `--write` is given.

## Which case you are in

| You have | Do |
|---|---|
| Files directly in `knowledge-base/`, several `##` entries per file, pointer lines in patches | Case A |
| `rules/` and `my-reference/` folders, entries without `kind:` | Case B |
| A hook copied before the trust check (no `hooks/kb_trust.py`) | Case C |
| No knowledge base yet | `kb.py init PLUGIN_DIR --skill NAME` |

## Case A: flat knowledge base

1. Preview: `python3 kb.py migrate <skill>/knowledge-base`. It lists where each `##` entry goes: `**Type:** CORRECTION` to `rules/`, everything else to `my-reference/`.
2. Write: add `--write`. The old flat files are removed; their entries now live one per file.
3. Fill in the `TODO` lines. `migrate` cannot know two things:
   - a rule's `overrides:`: copy the exact upstream line from the section its old `**Replaces:**` line named;
   - a reference entry's `read_when:`: use the situation from the entry's old pointer line in the patch.
4. Drop the pointer-line patches; the hook replaces them.
5. Add the hook if the plugin has none: `python3 kb.py init PLUGIN_DIR`. It keeps an existing `hooks.json` and says when you have to merge it by hand.
6. Check: `python3 kb.py validate <plugin>/skills/*`. It fails on every `TODO` left and on every `overrides:` line not found upstream.

## Case B: two folders, no `kind:`

1. `python3 kb.py migrate <skill>/knowledge-base --write`. It adds `kind`, `version: 1` and `status: needs-a-case`, keeps `overrides:` and `source:`, and moves a reference entry's "Read when ..." line into `read_when:`. The text the hook adds stays the same.
2. Set `status` by hand where you have recorded evidence (`ready`), or a passed baseline test (`active`, with `evidence:` naming its eval cases).
3. `python3 kb.py validate <plugin>/skills/*`, then rebuild the registry: `python3 kb_registry.py build <plugin>/skills/* --out <plugin>/registry.json`.

Case B is optional within format 1: older entries keep working with a warning.

## Case C: hook from before the trust check

1. Copy `inject_rules.py` and `kb_trust.py` from `skills/knowledge-base/scripts/` into the plugin's `hooks/`. `kb.py init` adds a missing `kb_trust.py` but keeps an existing `inject_rules.py`, so replace that file by hand.
2. Without a trust file the hook works as before. To turn the check on, follow "Set up the trust file" in `docs/security.md`: write the trust file with your source in it, write the manifest with `kb_trust.py manifest`, then pin it.

## Checked on real data

- work-plugins' knowledge base (82 entries in two folders): after Case B, 82 of 82 pass, and the hook text is the same for all 44 knowledge bases.
- work-plugins' flat knowledge base from before its PR #19 (63 files): Case A splits it into 94 entries, each waiting for its `TODO` lines, as intended.
