#!/usr/bin/env bash
# Run from any directory. No manuscript build and no checked-in asset fallback.
set -euo pipefail
if (( $# != 2 )); then
    printf 'usage: %s PROJECTION.json EMPTY_STAGING_DIR\n' "$0" >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
projection=$1
staging=$2
mkdir -p -- "$staging"
if [[ -n $(find "$staging" -mindepth 1 -maxdepth 1 -print -quit) ]]; then
    printf '%s must be empty for reproducibility verification\n' "$staging" >&2
    exit 2
fi
python3 -B "$here/render_primary.py" "$projection" "$staging/figures" --board-width 6.75 --matched-width 6.75
python3 -B "$here/render_main_tables.py" "$projection" "$staging/tables"
python3 -B "$here/render_supplement.py" "$projection" "$staging/tables"
