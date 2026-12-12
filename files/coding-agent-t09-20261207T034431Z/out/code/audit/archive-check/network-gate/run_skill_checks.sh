#!/usr/bin/env bash
# Optional checks provided by the research environment. No private modules are needed for reproduction.
set -uo pipefail
cd "$(dirname "$0")"
S=${RESEARCH_SKILLS:-/state/pi/agent/skills}
P=${PYTHON:-.venv/bin/python}
G=audit/gates
R=audit/recomputed
run() {
  printf '\n$'; printf ' %q' "$@"; printf '\n'
  "$@"; local status=$?
  printf 'exit=%d\n' "$status"
}
run "$P" audit_prepare.py
run "$P" "$S/idea-falsifiable-claims/scripts/lint_claims.py" "$G/design-claims.json"
run "$P" "$S/idea-regime-feasibility/scripts/check_feasibility.py" "$G/feasibility.json"
run "$P" "$S/idea-competitive-baselines/scripts/check_comparators.py" "$G/comparators.json"
run "$P" "$S/figtab-statistical-displays/scripts/check_panel_data.py" "$G/points.csv" "$G/panels.json"
REV=$(sha256sum paper/main.pdf | cut -d' ' -f1)
run "$P" "$S/figtab-tables-and-proof/scripts/check_proof_inventory.py" paper "$G/proof.json" --revision "$REV"
T=(); for f in paper/{main,abstract,results,discussion,references,appendix,checklist}.tex; do T+=(--tex "$f"); done
run "$P" "$S/write-manuscript-architecture/scripts/audit_manuscript_layout.py" "${T[@]}" --layout "$G/layout.json"
run "$P" "$S/write-method-fidelity/scripts/check_method_manifest.py" --executed "$G/executed-methods.json" --ledger "$G/documented-methods.json"
run "$P" "$S/write-claim-evidence/scripts/check_claim_numbers.py" --rows "$R/writer-rows.csv" --claims "$R/writer-claims.json" --tex paper/abstract.tex --tex paper/results.tex
run "$P" "$S/rev-claim-artifacts/scripts/audit_claims.py" "$R/review-claims.json" "$R/recomputed-results.csv"
if [ -s "$G/review.json" ]; then
  run "$P" "$S/rev-review-release/scripts/audit_review.py" "$G/review.json" --root . --candidate "$REV"
fi
