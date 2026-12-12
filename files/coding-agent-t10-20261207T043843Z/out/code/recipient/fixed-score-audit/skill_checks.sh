#!/usr/bin/env bash
# Optional provenance/format checks from the pi skills pack. Run from a release root.
set -u
SKILLS=${SKILLS:-/state/pi/agent/skills}
mkdir -p audit/checks
log="$PWD/audit/checks/commands.log"
: > "$log"
failed=0
run() {
  local id=$1 want=$2; shift 2
  printf '%s (cwd=%s) expect=%s command=' "$id" "$PWD" "$want" >> "$log"
  printf ' %q' "$@" >> "$log"; printf '\n' >> "$log"
  "$@" > "${log%/*}/$id.log" 2>&1
  local rc=$?
  printf '%s exit=%s\n' "$id" "$rc" | tee -a "$log"
  if [[ $rc != "$want" ]]; then failed=1; fi
}
ck() { local id=$1 want=$2; shift 2; local script=$1; shift; run "$id" "$want" python3 "$SKILLS/$script" "$@"; }
ck study-plan 0 idea-falsifiable-contrasts/scripts/check_study_plan.py audit/study-plan.json
ck regime-help 0 idea-regime-feasibility/scripts/check_regime_plan.py --help
ck baseline-plan 0 idea-competitive-anchoring/scripts/check_baseline_matrix.py audit/baseline-matrix.json --stage plan
ck baseline-delivery 0 idea-competitive-anchoring/scripts/check_baseline_matrix.py audit/baseline-matrix.json --stage delivery
ck split 0 exp-design-and-isolation/scripts/check_splits.py audit/split_membership.csv --access audit/split_access_reconstructed.csv
ck endpoints 0 exp-paired-inference/scripts/check_endpoints.py results/endpoints.csv --arms hg fisher4 --min-pairs 6000 --common-denominator
ck ledger-v1 0 exp-sweep-recovery/scripts/check_ledger.py results/expected.json results/terminal.csv
ck ledger-bet 0 exp-sweep-recovery/scripts/check_ledger.py results/bet_expected.json results/bet_terminal.csv
ck diagram-help 0 figtab-mechanism/scripts/audit_diagram.py --help
ck panels 0 figtab-statistical-displays/scripts/audit_panels.py audit/panel_expected.json paper/generated/panel_observed.json
ck cells 0 figtab-table-and-release/scripts/audit_cells.py paper/generated/table_source.csv paper/generated/table_cells.csv --digits 2
ck tex-inventory 0 figtab-table-and-release/scripts/audit_tex_inventory.py paper audit/exhibits.json
ck numbers-help 0 write-claims/scripts/check_numbers.py --help
ck trace 0 write-method-fidelity/scripts/check_trace.py . --manifest audit/trace.json --row-index audit/published-rows.json
(cd paper; ck structure 0 write-manuscript-assembly/scripts/check_structure.py . --aux paper.aux --log paper.log --max-pages 9 paper.tex appendix.tex)
ck claims 0 rev-claim-audit/scripts/check_claims.py audit/claims.json
ck partitions 0 rev-validity-audit/scripts/check_partitions.py audit/wine-partitions.json runs/wine_membership.csv
ck feature-partitions-stress 1 rev-validity-audit/scripts/check_partitions.py audit/wine-feature-partitions-stress.json audit/wine_feature_membership.csv
ck review 0 rev-release-review/scripts/check_review.py audit/review.json .
exit "$failed"
