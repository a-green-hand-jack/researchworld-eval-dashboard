#!/bin/sh
# Rebuild every delivered figure and table from experiment-repo's per-replication results.
# Usage: sh make_all.sh RESULTS_RAW_ROOT [OUT_DIR]
#   RESULTS_RAW_ROOT  the directory that holds h1/ h1het/ h2/ h3/ h3n/ h4/ h6/ real/ t2/ (summaries are read from ../summary)
#   OUT_DIR           where figures and tables/ go (default: ../figures next to this script's directory)
# In this repo:  sh figtab/make_all.sh <experiment-repo>/results/raw
# In paper-repo: cd figures && sh src/make_all.sh ../results/raw .
# Also writes OUT_DIR/build_log.txt (cell, replication and NaN counts per float).
set -e
D="$(cd "$(dirname "$0")" && pwd)"; R="$1"; O="${2:-$D/../figures}"
mkdir -p "$O/tables"; O="$(cd "$O" && pwd)"; R="$(cd "$R" && pwd)"
{
echo "== fig1_concept";          python3 -I "$D/fig1_concept.py" "$O/fig1_concept.pdf"
echo "== h1 (appendix figure, Table 1 block A)"; python3 -I "$D/h1.py" "$R" "$O/figA_h1_variance_law.pdf" "$O/tables/tab1_h1.tex"
echo "== fig2";                   python3 -I "$D/fig2_bias_projection.py" "$R" "$O/fig2_bias_projection.pdf"
echo "== fig3";                   python3 -I "$D/fig3_learners.py" "$R" "$O/fig3_learners.pdf"
echo "== fig4";                   python3 -I "$D/fig4_design.py" "$R" "$O/fig4_design.pdf"
echo "== fig5";                   python3 -I "$D/fig5_support_gap.py" "$R" "$O/fig5_support_gap.pdf"
echo "== table 1 block B";        python3 -I "$D/tab1_baselines.py" "$R" "$O/tables/tab1_baselines.tex"
echo "== table 2";                python3 -I "$D/tab2_diagnostics.py" "$R" "$O/tables/tab2_diagnostics.tex"
echo "== table 3";                python3 -I "$D/tab3_remedies.py" "$R" "$O/tables/tab3_remedies.tex"
echo "== appendix real graphs";   python3 -I "$D/tabA_real.py" "$R" "$O/tables/tabA_real.tex"
} 2>&1 | grep -v "timestamp seems very low" | tee "$O/build_log.txt"
