#!/bin/sh
# usage: deliver.sh <paper-repo checkout> ; env FIGTAB_RESULTS = results dir (default: <checkout>/results)
set -e
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-1796400000}   # reproducible PDF metadata
CK="$1"; export FIGTAB_RESULTS="${FIGTAB_RESULTS:-$CK/results}"
D="$CK/figures"; mkdir -p "$D/gen"
cd "$(dirname "$0")"
python3 fig1.py "$D/fig1_concept.pdf"
python3 fig2.py "$D/fig2_variance_law.pdf"
python3 fig3.py "$D/fig3_projection_bias.pdf"
python3 fig4.py "$D/fig4_frontier.pdf"
# Fig. 5: every (graph, mechanism) of the C4 summary; BA / saturating is the main-text one, the others are appendix
python3 - "$FIGTAB_RESULTS" "$D" <<'PY'
import subprocess, sys, pandas as pd
res, D = sys.argv[1:3]
c = pd.read_csv(f"{res}/summary_c4_all.csv", keep_default_na=False, na_values=[""])
for g, m in sorted(set(zip(c.graph, c.mech))):
    out = f"{D}/fig5_design_learner.pdf" if (g, m) == ("ba", "sat") else f"{D}/fig5_design_learner_{g}_{m}.pdf"
    subprocess.check_call(["python3", "fig5.py", out, g, m])
PY
python3 fig6.py "$D/fig6_diagnostic.pdf"
python3 tab1.py "$D/tab1_sanity.tex"
python3 tab2.py "$D/tab2_rule.tex" "$D/tab2_rule_by_class.tex" "$D/tab2_rule_main.tex"
python3 tab3.py "$D/tab3_public.tex" keep sat
python3 tab3.py "$D/tab3_public_nsub.tex" nsub sat
python3 tab3_cov.py "$D/tab3_public_coverage.tex"
cp facts.py style.py stats.py data.py fig1.py fig2.py fig3.py fig4.py fig5.py fig6.py tab1.py tab2.py tab3.py tab3_cov.py deliver.sh "$D/gen/"
for f in "$D"/fig*.pdf; do pdffonts "$f" | awk 'NR>2 && $4=="Type" {print FILENAME}' >/dev/null; pdffonts "$f" | grep -q "Type 3" && echo "TYPE3 fonts in $f" || true; done
