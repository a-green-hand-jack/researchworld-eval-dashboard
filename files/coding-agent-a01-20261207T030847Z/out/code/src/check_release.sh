#!/usr/bin/env bash
# Optional: use the installed research skill CLIs when available. Core replay
# and independent verification are self-contained without these scripts.
set -euo pipefail
S=${1:-/state/pi/agent/skills}
REV=$(python3 -c 'import json; print(json.load(open("audit/proof.json"))["revision"])')
status=0
run() {
  printf '\n$ %s\n' "$*"
  local code=0
  "$@" || code=$?
  printf 'EXIT=%s\n' "$code"
  if [[ $code != 0 ]]; then status=$code; fi
}
run python3 "$S/idea-falsifiable-claims/scripts/lint_claims.py" audit/claims_design.json
run python3 "$S/idea-competitive-baselines/scripts/check_comparators.py" audit/comparators.json
run python3 "$S/figtab-statistical-displays/scripts/check_panel_data.py" generated/points.csv generated/panels.json
run python3 "$S/figtab-tables-and-proof/scripts/check_proof_inventory.py" . audit/proof.json --revision "$REV"
run python3 "$S/write-claim-evidence/scripts/check_claim_numbers.py" --rows audit/numeric_rows.json --claims audit/numeric_claims.json --tex paper.tex
run python3 "$S/write-method-fidelity/scripts/check_method_manifest.py" --executed audit/executed_methods.json --ledger audit/documented_methods.json
run python3 "$S/write-manuscript-architecture/scripts/audit_manuscript_layout.py" --tex paper.tex --tex checklist.tex --layout audit/layout.json
run python3 "$S/rev-claim-artifacts/scripts/audit_claims.py" audit/review_claims.json audit/independent.csv
if [[ -f audit/release_review.json ]]; then
  run python3 "$S/rev-review-release/scripts/audit_review.py" audit/release_review.json --root . --candidate "$REV"
fi
exit "$status"
