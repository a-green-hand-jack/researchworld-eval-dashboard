#!/usr/bin/env bash
# Run from any location, but place the isolated reproduction under the artifact root.
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-verify}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
py=${PYTHON:-.venv/bin/python}
if [[ "$mode" == verify ]]; then
    sha256sum -c SHA256SUMS
    "$py" -m unittest discover -s code -v
    "$py" code/check_pdf.py paper/paper.pdf
elif [[ "$mode" == full ]]; then
    out=${2:-reproduced}
    if [[ -e "$out" ]]; then
        printf 'Refusing to overwrite existing output: %s\n' "$out" >&2
        exit 2
    fi
    mkdir -p "$out"
    { time "$py" code/acquire.py --out "$out/data"; } 2>&1 | tee "$out/data.log"
    { time "$py" code/replay.py --data "$out/data" --out "$out/run"; } 2>&1 | tee "$out/replay.log"
    { time "$py" code/summarize.py --run "$out/run" --out "$out/run/summary"; } 2>&1 | tee "$out/summary.log"
    "$py" code/verify_results.py --run "$out/run" --data "$out/data" | tee "$out/verify.log"
    "$py" code/compare_runs.py results/main "$out/run"
    "$py" code/displays.py --run "$out/run" --out "$out/generated"
    # Numerical assets regenerated. Keep original measured timings in the manuscript when reproducing pages.
    for file in paper/generated/*.tex; do
        name=${file##*/}
        if [[ "$name" == numbers.tex ]]; then
            diff -u <(grep -vF '\Refit' "$file") <(grep -vF '\Refit' "$out/generated/$name")
        else
            diff -u "$file" "$out/generated/$name"
        fi
    done
    mkdir -p "$out/build/generated"
    cp paper/{paper.tex,references.bib,neurips_2026.sty,checklist.tex} "$out/build/"
    cp "$out/generated/"* "$out/build/generated/"
    cp paper/generated/numbers.tex "$out/build/generated/numbers.tex"
    (cd "$out/build"; latexmk -pdf -halt-on-error -interaction=nonstopmode paper.tex) > "$out/build.log" 2>&1
    "$py" code/check_pdf.py "$out/build/paper.pdf" --against paper/paper.pdf
else
    printf 'Usage: bash reproduce.sh [verify|full [fresh-output-directory]]\n' >&2
    exit 2
fi
