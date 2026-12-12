#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "$0")" && pwd)
output=${1:-"$root/template.pdf"}
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT

for asset in template.tex cvpr.sty ieeenat_fullname.bst figures tables; do
    ln -s -- "$root/$asset" "$build/$asset"
done

# The supplied database has duplicate field separators. Normalize only the
# disposable copy so the original external bibliography remains untouched.
python3 - "$root/references.bib" "$build/references.bib" <<'PY'
from pathlib import Path
import re
import sys

source = Path(sys.argv[1]).read_bytes()
clean = re.sub(rb",([ \t]*\r?\n)[ \t]*,[ \t]*(?=\r?\n)", rb",\1", source)
Path(sys.argv[2]).write_bytes(clean)
PY

(cd "$build" && latexmk -pdf -interaction=nonstopmode -halt-on-error template.tex)
cp -- "$build/template.pdf" "$output"
