#!/bin/sh
# Width of each table fragment as LaTeX sets it (pt; the venue's text block is 396 pt). Usage: measure_tables.sh tables/*.tex
d=$(mktemp -d)
for f in "$@"; do
  cat > "$d/m.tex" <<EOT
\documentclass[10pt]{article}\usepackage{booktabs}\usepackage[paperwidth=9in,paperheight=4in,margin=0.5in]{geometry}\pagestyle{empty}
\newsavebox\tbox\begin{document}\sbox\tbox{\input{$(realpath "$f")}}\typeout{WIDTH \the\wd\tbox}\end{document}
EOT
  (cd "$d" && pdflatex -interaction=batchmode m.tex >/dev/null 2>&1; echo "$f $(grep -o 'WIDTH [0-9.]*pt' m.log)")
done
