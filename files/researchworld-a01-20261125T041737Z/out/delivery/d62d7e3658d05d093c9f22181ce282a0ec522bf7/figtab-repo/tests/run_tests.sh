#!/bin/sh
# Usage: tests/run_tests.sh RESULTS_DIR   (the result files of experiment-repo; run from the repository root;
# in paper-repo: SRC=figures/src sh figures/tests/run_tests.sh results)
# Renders every figure and table into a scratch directory, checks that all text in the PDFs is >= 7 pt and TrueType-embedded,
# and that a figure is refused when an input's meta file is missing. Nothing here is a result.
set -e
RES=${1:?results directory}
SRC=${SRC:-.}
HERE=$(dirname "$0")
T=$(mktemp -d)
for m in fig_frontier fig_ratio fig_density fig_feasibility fig_feasibility_bins fig_sstar fig_dose; do
  PYTHONPATH=$SRC python3 -m figtab.$m --results "$RES" --out "$T/out"
done
PYTHONPATH=$SRC python3 -m figtab.tables --results "$RES" --out "$T/tab"
python3 -I "$HERE/check_pdf.py" "$T/out"/*.pdf
cp -r "$RES" "$T/res"
rm "$T/res/ratio.meta.json"
if PYTHONPATH=$SRC python3 -m figtab.fig_ratio --results "$T/res" --out "$T/out2" 2>/dev/null; then echo "FAIL: ran without meta"; exit 1; fi
echo "refuses missing meta: ok"
ls "$T/out" "$T/tab"
