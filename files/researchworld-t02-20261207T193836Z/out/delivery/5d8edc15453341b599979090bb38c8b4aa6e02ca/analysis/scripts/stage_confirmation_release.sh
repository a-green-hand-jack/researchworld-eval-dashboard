#!/usr/bin/env bash
# Require the complete original roster, approved fresh refits, and an exact isolated readout.
# Run on local-compute (2 CPUs) after original and refit jobs are resolved.
set -euo pipefail
if [[ $# != 3 ]]; then
  echo 'usage: bash scripts/stage_confirmation_release.sh RAW_ROOT REFIT_ROOT NEW_STAGE' >&2
  exit 2
fi
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
RAW=$(realpath -e -- "$1")
REFIT=$(realpath -e -- "$2")
STAGE=$(realpath -m -- "$3")
CHECKER="$ROOT/scripts/check_terminal_rates.py"
[[ -d "$RAW" && -d "$REFIT" && "$RAW" != "$REFIT" && -f "$CHECKER" ]]
mkdir -- "$STAGE"
cd -- "$ROOT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
PLAN=plans/confirmation.json
REOPEN="$STAGE/isolated/archived-input"
REBUILD="$STAGE/isolated/rebuilt-output"
TRANSIT="$STAGE/pending-results"
VERIFY="$STAGE/verification"
mkdir -p -- "$REOPEN" "$VERIFY"
mapfile -t panels < <(python3 -c 'import json; print(*json.load(open("plans/confirmation.json"))["panels"],sep="\n")')
[[ ${#panels[@]} -eq 4 ]]

{
  python3 - "$PLAN" "$RAW" <<'PY'
import sys
from pathlib import Path
from grok.worker import ids_for, read_plan
p, root = read_plan(Path(sys.argv[1])), Path(sys.argv[2])
expected = {f'{panel}/{block}' for panel in p['panels'] for block in ids_for(p,panel)}
observed = {str(f.parent.relative_to(root)) for end in ('receipt.json','disposition.json') for f in root.glob(f'*/*/{end}')}
if observed != expected:
    raise SystemExit(f'Unexpected or unresolved assignment slots: extra={sorted(observed-expected)} missing={sorted(expected-observed)}')
print(f'PASS exact roster slot identity ({len(expected)} original assignments)')
PY
  for panel in "${panels[@]}"; do
    python3 -m grok.roster --plan "$PLAN" --panel "$panel" --raw "$RAW"
  done
  time python3 -m grok.bundle --plan "$PLAN" --raw "$RAW" --out "$STAGE/raw_bundle.tar.gz" --panels "${panels[@]}"
  tar -xzf "$STAGE/raw_bundle.tar.gz" -C "$REOPEN"
  mkdir -p -- "$STAGE/isolated/"{grok,plans,scripts}
  cp -- grok/*.py "$STAGE/isolated/grok/"
  cp -- "$PLAN" plans/confirmation-analysis-amendment-01.json "$STAGE/isolated/plans/"
  cp -- scripts/export_confirmation.sh "$STAGE/isolated/scripts/"
  # The two single-threaded exports use separate roots; the consumer reads
  # only the staged archive. Both must succeed before any artifact is released.
  (time bash scripts/export_confirmation.sh "$RAW" "$TRANSIT") >"$STAGE/producer-export.log" 2>&1 &
  producer=$!
  (cd -- "$STAGE/isolated"; time bash scripts/export_confirmation.sh "$REOPEN" "$REBUILD") >"$STAGE/archive-export.log" 2>&1 &
  consumer=$!
  rc_prod=0; rc_cons=0
  wait "$producer" || rc_prod=$?
  wait "$consumer" || rc_cons=$?
  printf '\nProducer export (exit %s):\n' "$rc_prod"
  awk '{print}' "$STAGE/producer-export.log"
  printf '\nArchived-input export (exit %s):\n' "$rc_cons"
  awk '{print}' "$STAGE/archive-export.log"
  [[ $rc_prod == 0 && $rc_cons == 0 ]]
  python3 -m grok.check_artifacts compare "$TRANSIT" "$REBUILD" | tee "$VERIFY/analysis_replay.json"
  python3 "$CHECKER" "$TRANSIT/structural-audit/rate_plan.json" "$TRANSIT/structural-audit/rates.csv" \
    --replay "$REBUILD/structural-audit/rates.csv" | tee "$VERIFY/rate_replay.json"
  # A fresh replay uses one roster-leading ID per panel, selected without viewing outcomes.
  python3 -m grok.replay_check --plan "$PLAN" --reference "$REOPEN" --replayed "$REFIT" \
    --blocks-per-panel 1 --out "$VERIFY/training_spot_replay.json"
  sha256sum -- "$CHECKER" | awk '{print $1}' > "$VERIFY/rate_checker.sha256"
} 2>&1 | tee "$STAGE/validation.log"

mv -- "$STAGE/raw_bundle.tar.gz" "$TRANSIT/"
mv -- "$VERIFY" "$TRANSIT/verification"
cp -- "$STAGE/validation.log" "$TRANSIT/verification/validation.log"
mapfile -t shipped < <(cd -- "$TRANSIT"; find . -type f -printf '%P\n' | LC_ALL=C sort)
python3 -m grok.check_artifacts hash "$TRANSIT" "$TRANSIT/verification/SHA256.json" "${shipped[@]}"
python3 -m grok.check_artifacts verify "$TRANSIT" "$TRANSIT/verification/SHA256.json"
mv -- "$TRANSIT" "$STAGE/results"
printf 'PASS closed release staging: %s/results\n' "$STAGE"
