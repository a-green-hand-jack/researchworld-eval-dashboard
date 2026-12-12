#!/usr/bin/env bash
# Run in the release root; optionally point SKILL_PACK to a copy of the installed skills.
set -uo pipefail
pack=${SKILL_PACK:-/state/pi/agent/skills}
cd "$(dirname "$0")/.."
mkdir -p audit/checks
report=audit/checks/commands.tsv
printf 'check\texit\tdisposition\tcommand\n' > "$report"
failed=0
run() {
    local name=$1 mode=$2 script=$3 code dispo
    shift 3
    python3 "$pack/$script" "$@" > "audit/checks/$name.log" 2>&1
    code=$?
    if [[ $mode = NA ]]; then dispo='preflight only, not a pass'; elif [[ $code = 0 ]]; then dispo='passed declared structural scope'; else dispo='finding'; failed=1; fi
    printf '%s\t%s\t%s\t%s\n' "$name" "$code" "$dispo" "python3 $pack/$script $*" >> "$report"
}
run study applied idea-falsifiable-contrasts/scripts/check_study_plan.py audit/study_plan.json
run regime NA idea-regime-feasibility/scripts/check_regime_plan.py --help
run baseline-plan applied idea-competitive-anchoring/scripts/check_baseline_matrix.py audit/baseline_plan.json --stage plan
run baseline-delivery applied idea-competitive-anchoring/scripts/check_baseline_matrix.py audit/baseline_delivery.json --stage delivery
run split-access applied exp-design-and-isolation/scripts/check_splits.py runs/membership.csv --access runs/access.csv
run count-applied applied exp-paired-inference/scripts/check_endpoints.py audit/endpoints.csv --arms trace random --min-pairs 1 --common-denominator
run ledger applied exp-sweep-recovery/scripts/check_ledger.py runs/expected.json runs/terminal.csv
run diagram NA figtab-mechanism/scripts/audit_diagram.py --help
run panels applied figtab-statistical-displays/scripts/audit_panels.py results/panel_expected.json results/panel_observed.json
for i in 0 1 2; do
  run "cells-$i" applied figtab-table-and-release/scripts/audit_cells.py "results/table_source$i.csv" "results/table_cells$i.csv" --digits "$i"
done
run inventory applied figtab-table-and-release/scripts/audit_tex_inventory.py . audit/exhibits.json
run numbers applied write-claims/scripts/check_numbers.py . --plan audit/claim_sites.json paper/paper.tex paper/appendix.tex paper/checklist.tex
run trace applied write-method-fidelity/scripts/check_trace.py . --manifest audit/method_trace.json --row-index audit/published_rows.json
run structure applied write-manuscript-assembly/scripts/check_structure.py . --aux build/paper.aux --log build/paper.log --first pages:first --last pages:last --back pages:back --max-pages 9 paper/paper.tex paper/appendix.tex paper/checklist.tex
run claims applied rev-claim-audit/scripts/check_claims.py audit/claims.json
run partitions applied rev-validity-audit/scripts/check_partitions.py runs/design.json runs/roles.csv
run review applied rev-release-review/scripts/check_review.py audit/review.json .
exit "$failed"
