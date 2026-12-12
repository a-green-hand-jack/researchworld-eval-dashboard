#!/usr/bin/env bash
# Robustness of the scorecard to solver optimality gaps: rerun the analyses of H1-H4/H6 on a copy of the repository with every cost
# replaced by its proven lower bound (COST_BOUND=lower, see analysis/common.py) and compare the scorecards.
# Usage: scripts/bound_robustness.sh [workdir]   -> results/tables/bound_robustness.csv
set -euo pipefail
cd "$(dirname "$0")/.."
W="${1:-../lb_copy}"
mkdir -p "$W"
rsync -a --exclude .git --exclude '*.orig' --exclude __pycache__ ./ "$W"/
(cd "$W" && export COST_BOUND=lower PYTHONPATH=. && for a in h1_h4 h2 h3 h6; do python3 analysis/$a.py main > /dev/null; done \
  && python3 analysis/h2_release.py > /dev/null && python3 analysis/scorecard.py > /dev/null)
python3 - "$W" <<'P'
import sys, pandas as pd
a = pd.read_csv("results/release/scorecard.csv"); b = pd.read_csv(sys.argv[1] + "/results/release/scorecard.csv")
k = ["h_id", "statistic_name", "leaderboard_or_setting"]
m = a[k + ["value", "ci_lo", "ci_hi", "verdict"]].merge(b[k + ["value", "ci_lo", "ci_hi", "verdict"]], on=k, suffixes=("_upper", "_lower"))
m["verdict_changes"] = m.verdict_upper != m.verdict_lower
m.to_csv("results/tables/bound_robustness.csv", index=False)
print("rows", len(m), "verdicts that change:", int(m.verdict_changes.sum()))
P
