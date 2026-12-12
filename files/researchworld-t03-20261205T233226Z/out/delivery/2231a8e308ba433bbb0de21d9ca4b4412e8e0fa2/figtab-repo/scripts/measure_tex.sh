#!/bin/sh
# usage: measure_tex.sh TABLE.tex  -> prints the typeset width x height (in) of the tabular at the NeurIPS body size (10 pt Times, natural size of the tabular; it must be <= 5.5 in wide)
set -e
D=$(mktemp -d); cp "$1" "$D/t.tex"
cat > "$D/m.tex" <<'TEX'
\documentclass[10pt]{article}
\usepackage[T1]{fontenc}\usepackage{newtxtext}\usepackage{booktabs}
\usepackage[active,tightpage]{preview}
\setlength{\PreviewBorder}{0pt}
\begin{document}
\begin{preview}\input{t}\end{preview}
\end{document}
TEX
(cd "$D" && pdflatex -interaction=nonstopmode m.tex >/dev/null 2>&1) || { echo "LaTeX failed"; (cd "$D" && pdflatex -interaction=nonstopmode m.tex | tail -20); exit 1; }
pdfinfo "$D/m.pdf" | awk '/Page size/ {printf "%.2f in wide x %.2f in tall\n", $3/72, $5/72}'
cp "$D/m.pdf" "${2:-/tmp/measure.pdf}"
