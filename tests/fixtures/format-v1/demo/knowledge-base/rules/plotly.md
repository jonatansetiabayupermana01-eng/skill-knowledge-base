---
kind: rule
version: 1
status: active
source: case
overrides:
  - "Use matplotlib for every chart."
evidence: [plot-library]
verified: 2026-12-22
upstream_commit: abc1234
---
## Use plotly

Use plotly for every chart.

**Reason:** The dashboards embed plotly figures only.
**Evidence:** plot-library, failed 3/3 without the rule.
