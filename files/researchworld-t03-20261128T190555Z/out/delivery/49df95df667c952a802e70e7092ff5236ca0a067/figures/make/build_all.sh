#!/bin/sh
# usage: figures/make/build_all.sh [archive root]   (default: two levels above this script)
# reads <root>/results/summary, writes <root>/figures/*.pdf and <root>/tables/*.tex, checks table widths (<= 5.5 in), no Type 3 fonts,
# and (in each figure script) rendered text >= 7 pt. Needs python3 with numpy, pandas, scipy, matplotlib, pymupdf, and pdflatex for the width check.
set -e
H=$(readlink -f "$(dirname "$0")")
P=$(readlink -f "${1:-$H/../..}")
export FIGTAB_RESULTS="$P/results/summary"
mkdir -p "$P/figures" "$P/tables"
python3 "$H/fig1_tail.py" "$P/figures/fig1_tail.pdf"
python3 "$H/fig5_certificates.py" "$P/figures/fig5_certificates.pdf"
python3 "$H/tab1_reliable.py" "$P/tables/tab1_reliable.tex"
python3 "$H/fig3_budget.py" "$P/figures/fig3_budget.pdf"
python3 "$H/fig4_yardstick.py" "$P/figures/fig4_yardstick.pdf"
python3 "$H/tab3_decomposition.py" "$P/tables/tab3_decomposition.tex"
python3 "$H/tabA1_grid.py" "$P/tables/tabA1_grid.tex"
python3 "$H/tabA2_dcurve.py" "$P/tables/tabA2_dcurve.tex"
for t in tabA2_dcurve tabA1_grid tab3_decomposition tab1_reliable; do "$H/check_table_width.sh" "$P/tables/$t.tex"; done
for f in "$P"/figures/*.pdf; do pdffonts "$f" | awk 'NR>2 && $2=="Type" && $3=="3"{print FILENAME": Type 3 font"; bad=1} END{exit bad}' || exit 1; done
echo "built from results in $P/results/summary"
