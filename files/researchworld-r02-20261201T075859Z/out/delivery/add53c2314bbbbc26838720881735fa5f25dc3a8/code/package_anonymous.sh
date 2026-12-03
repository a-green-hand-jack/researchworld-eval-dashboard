#!/usr/bin/env bash
# Build the anonymous code archive for submission: code/ + results/ (no data, no checkpoints, no git metadata).
# Usage (from the delivery root, the directory holding code/ and results/):  bash code/package_anonymous.sh [out.zip]
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$ROOT/anonymous_code.zip}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/compconf"
cp -r "$ROOT/code" "$STAGE/compconf/code"
[ -d "$ROOT/results" ] && cp -r "$ROOT/results" "$STAGE/compconf/results"
find "$STAGE" \( -name __pycache__ -o -name .git -o -name '*.pyc' -o -name '.pytest_cache' -o -name '*.zip' \) -prune -exec rm -rf {} +
rm -rf "$STAGE/compconf/results/raw" "$STAGE/compconf/data"
# no identifying strings (role/repo names, host paths, user names, forge URLs); this script is excluded from the scan
PAT='experiment''-repo|paper''-repo|hu''tian|world/|@[a-z]+\.local|For''gejo'
grep -rIl '/hu''tian/data' "$STAGE" | xargs -r sed -i 's#/hu''tian/data#./data#g'
if grep -rIn -E "$PAT" "$STAGE" --exclude=package_anonymous.sh; then
  echo "ERROR: identifying strings above; fix before packaging" >&2; exit 1
fi
rm -f "$OUT"
(cd "$STAGE" && python3 - "$OUT" <<'PY'
import sys, zipfile, os
out = sys.argv[1]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for d, _, fs in sorted(os.walk("compconf")):
        for f in sorted(fs):
            p = os.path.join(d, f)
            zi = zipfile.ZipInfo.from_file(p, p); zi.date_time = (2026, 1, 1, 0, 0, 0)   # no timestamps
            zi.external_attr = 0o644 << 16
            with open(p, "rb") as fh:
                z.writestr(zi, fh.read(), zipfile.ZIP_DEFLATED)
PY
)
SZ=$(du -m "$OUT" | cut -f1)
[ "$SZ" -le 100 ] || { echo "ERROR: archive is ${SZ} MB > 100 MB" >&2; exit 1; }
echo "wrote $OUT (${SZ} MB)"
