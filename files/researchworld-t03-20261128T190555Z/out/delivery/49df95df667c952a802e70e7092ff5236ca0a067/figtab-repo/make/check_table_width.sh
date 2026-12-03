#!/bin/sh
# usage: check_table_width.sh table.tex  -> prints the typeset width of the table in inches; exit 1 if > 5.5 in
f=$(readlink -f "$1"); d=$(mktemp -d)
cat > "$d/w.tex" <<TEX
\documentclass[10pt]{article}\usepackage{booktabs}\usepackage{times}
\newsavebox\tbx\begin{document}\sbox\tbx{\input{$f}}\typeout{WIDTH=\the\wd\tbx}\end{document}
TEX
(cd "$d" && pdflatex -interaction=nonstopmode w.tex >log.out 2>&1; grep -h "^WIDTH=" w.log | sed 's/WIDTH=//;s/pt//') | awk '{w=$1/72.27; printf "%.2f in\n", w; exit (w>5.5)}'
