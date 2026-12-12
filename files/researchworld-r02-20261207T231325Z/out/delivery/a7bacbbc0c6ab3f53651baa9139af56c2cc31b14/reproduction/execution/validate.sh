#!/usr/bin/env bash
# Execute the installed skills' schema/parity gates against audited artifacts.
set -euo pipefail
PACK="${1:?Installed skill package directory}"
RES="${2:?Results directory}"
LOG="${3:?Validation log directory}"
mkdir -p "$LOG"
run() {
  local name="$1"; shift
  printf '%q ' "$@" >> "$LOG/commands.txt"; printf '\n' >> "$LOG/commands.txt"
  local rc=0
  "$@" > "$LOG/$name.json" || rc=$?
  printf 'exit=%s\n' "$rc" >> "$LOG/commands.txt"
  return "$rc"
}
run ledger python3 "$PACK/exp-sweep-recovery/scripts/check_ledger.py" "$RES/expected.json" "$RES/terminal.csv"
run splits python3 "$PACK/exp-design-and-isolation/scripts/check_splits.py" "$RES/consumed_membership.csv" --access "$RES/data_access.csv"
for x in "$RES/endpoint_audit/"*.csv; do
  filename=$(basename "$x" .csv)
  IFS=_ read -r cell method sep reference a b <<< "$filename"
  case "$cell" in
    D10-P03-N1599-FAR) n=1280;;
    D10-P03-N1599-OVERLAP) n=768;;
    D10-P03-N099-FAR|D10-P03-N399-FAR) n=256;;
    *) echo "unplanned endpoint audit input $x" >&2; exit 2;;
  esac
  run "$filename" python3 "$PACK/exp-paired-inference/scripts/check_endpoints.py" "$x" --arms "$method" "$reference" --min-pairs "$n" --common-denominator
done
