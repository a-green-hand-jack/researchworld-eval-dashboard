#!/usr/bin/env bash
# Run from the artifact root after manuscript build and code/audit_inputs.py.
set -u
pack=${PI_SKILLS_ROOT:-/state/pi/agent/skills}
mkdir -p audit/check-logs
fail=0
run() {
  local name=$1 skill=$2 tool=$3; shift 3
  local cmd=(python3 "$pack/$skill/scripts/$tool.py" "$@")
  { printf '%q ' "${cmd[@]}"; printf '\n'; } | tee -a audit/check-logs/commands.txt
  "${cmd[@]}" > "audit/check-logs/$name.log" 2>&1
  local rc=$?
  printf '%s %d\n' "$name" "$rc" | tee -a audit/check-logs/commands.txt
  if [ "$rc" -ne 0 ]; then tail -16 "audit/check-logs/$name.log"; fail=1; fi
}
: > audit/check-logs/commands.txt
run contrast idea-falsifiable-contrasts check_study_plan audit/study_plan.json
run regime-not-applicable idea-regime-feasibility check_regime_plan --help
run competitor idea-competitive-anchoring check_baseline_matrix audit/baseline_matrix.json --stage delivery
run split exp-design-and-isolation check_splits results/membership.csv --access results/data_access.csv
run paired exp-paired-inference check_endpoints results/endpoint.csv --arms kernel64 kernel256 --min-pairs 320 --common-denominator
run ledger exp-sweep-recovery check_ledger results/expected.json results/terminal.csv
run diagram-not-applicable figtab-mechanism audit_diagram --help
run panels figtab-statistical-displays audit_panels audit/accuracy-expected.json audit/accuracy-rendered.json
for d in 0 1 3; do
  run cells-$d figtab-table-and-release audit_cells audit/cells-source-$d.csv audit/cells-rendered-$d.csv --digits "$d"
done
run inventory figtab-table-and-release audit_tex_inventory paper "$PWD/audit/inventory.json"
run numbers write-claims check_numbers --plan audit/number-sites.json . paper/generated/numbers.tex
run trace write-method-fidelity check_trace --manifest audit/method-trace.json --row-index audit/published-rows.json .
run structure write-manuscript-assembly check_structure --aux paper.aux --log paper.log --max-pages 9 paper paper.tex appendix.tex results-text.tex checklist.tex
run claim rev-claim-audit check_claims audit/claims.json
run validity rev-validity-audit check_partitions audit/partitions.json audit/roles.csv
run release rev-release-review check_review audit/review.json .
exit "$fail"
