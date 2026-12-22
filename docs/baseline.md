# Baseline results

What has been measured so far, so later changes can be compared against it. Update this page whenever a test below is run again.

## Real Claude Code test of the rules hook

| Item | Value |
|---|---|
| Date | 2026-12-21 |
| Commit | `e726fd6` (merged in PR #10, main `9396223`) |
| Script | `bash tests/e2e/run_e2e.sh` |
| Where | The owner's own computer, Claude Code signed in |
| Result | 6 passed, 0 failed |

The six runs and what each one checks:

| Run | Hook | Expected | Checks |
|---|---|---|---|
| `hook-1`, `hook-2` | on | plotly | the rule reaches the model when Claude invokes the skill |
| `hook-typed` | on | plotly | the rule reaches the model when the user types `/kbtest:kbtest-plot` |
| `other-skill` | on | any library | the run itself works for a skill without a knowledge base |
| `no-hook-1`, `no-hook-2` | off | matplotlib | without the hook the model follows the upstream line, so the plotly result above comes from the hook |

The script also checks the hook log for the other skill: the hook added 0 characters to it.

### What it proves

- Claude Code delivers the hook text for both entry points, a skill call and a typed slash command.
- With the hook the model follows a rule that overrides an upstream line. Without it, the same rule sitting only as a file in `knowledge-base/` is ignored.
- The hook stays silent for a skill that has no knowledge base.

### What it does not prove

- One run per case and one rule in one test plugin. It shows the mechanism works, not how often a rule is followed across many prompts, models or skills.
- It does not show that any real knowledge-base entry improves results. That needs the per-entry baseline test in the README, step 5.
- The run is manual and needs a signed-in Claude Code, so CI does not run it. The per-run outputs (`tests/e2e/out/`) were not saved in the repo.

## Automatic checks

Run by `.github/workflows/checks.yml` on every pull request and every push to `main`.

| Check | Result at `9396223` |
|---|---|
| `python3 -m unittest discover -s tests` | 28 tests OK |
| `check_kb.py` on `tests/e2e/plugin/skills/*` | 2/2 files pass |
| `bash -n tests/e2e/run_e2e.sh` | OK |
