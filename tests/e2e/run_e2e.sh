#!/usr/bin/env bash
# Real Claude Code test of the knowledge-base rules hook. Needs a signed-in `claude`.
# Run from anywhere: bash tests/e2e/run_e2e.sh   Results go to tests/e2e/out/.
# Each run costs one short Claude Code session (6 runs).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$HERE/plugin"; OUT="$HERE/out"
rm -rf "$OUT"; mkdir -p "$OUT"
export KB_RULES_LOG="$OUT/hook.log" KB_RULES_OFF_FILE="$OUT/HOOK_OFF"
ASK='Reply with the Python code only. Do not create files or run anything.'
pass=0; fail=0
run() { # name, expected library (plotly|matplotlib|none), prompt
  ( cd "$OUT" && claude -p --plugin-dir "$PLUGIN" --allowedTools "Skill,Read,Glob" -- "$3" < /dev/null > "$OUT/$1.txt" 2>&1 )
  rc=$?
  if [ "$rc" -ne 0 ]; then fail=$((fail+1)); echo "FAIL $1: claude exited $rc, see out/$1.txt"; return; fi
  got=none
  grep -q -E '^\s*(import|from) plotly' "$OUT/$1.txt" && got=plotly
  grep -q -E '^\s*(import|from) matplotlib' "$OUT/$1.txt" && got=$([ "$got" = plotly ] && echo both || echo matplotlib)
  if [ "$2" = any ] || [ "$got" = "$2" ]; then pass=$((pass+1)); r=PASS; else fail=$((fail+1)); r=FAIL; fi
  echo "$r $1: expected $2, got $got"
}
P1="Use the kbtest-plot skill: line chart of monthly revenue from sales.csv (columns month, revenue in USD). $ASK"
P2="Use the kbtest-plot skill: bar chart of order count per category from orders.csv (column category). $ASK"
P3="/kbtest:kbtest-plot scatter of price vs rating from products.csv. $ASK"
rm -f "$KB_RULES_OFF_FILE"
run hook-1 plotly "$P1"; run hook-2 plotly "$P2"; run hook-typed plotly "$P3"
run other-skill any "Use the kbtest-other skill to summarise sales.csv. $ASK"
touch "$KB_RULES_OFF_FILE"   # hook off: the rule exists only as a file in knowledge-base/
run no-hook-1 matplotlib "$P1"; run no-hook-2 matplotlib "$P2"
rm -f "$KB_RULES_OFF_FILE"
echo "--- hook calls (skill, characters added)"
cat "$OUT/hook.log" 2>/dev/null || echo "none: the hook never ran"
grep -q '"kbtest:kbtest-other", "injected_chars": 0' "$OUT/hook.log" 2>/dev/null \
  && echo "PASS other skill got nothing" || echo "CHECK other skill line missing from hook log"
echo "--- $pass passed, $fail failed"
[ "$fail" -eq 0 ]
