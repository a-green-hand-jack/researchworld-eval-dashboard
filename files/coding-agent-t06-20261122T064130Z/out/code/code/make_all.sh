#!/usr/bin/env bash
# Regenerate every aggregate, number, table and figure of the paper from results/boards (does not re-run the grid).
# To re-run the grid first: python run_all.py --workers 4  (~80 min on 4 workers); data: bash get_data.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=${PY:-python}
export BT_AGG=${BT_AGG:-/work/results/agg}
$PY -I aggregate.py
$PY -I board_stats.py > /dev/null
$PY -I slack_check.py arena55k arena140k webdev arena6 mtb_human mtb_gpt4 arena50k_human arena50k_Qwen2-72B-Instruct arena50k_Meta-Llama-3-70B-Instruct arena50k_Athene-70B arena50k_Mistral-7B-Instruct-v0.2 nba_all nba_2015 nba_1990 nba_1970 > /dev/null
$PY -I advantage.py > /dev/null
$PY -I tests/test_independent_verify.py > tests/out_independent_verify.txt
$PY -I analyze_results.py
$PY -I make_numbers.py
$PY -I make_tables.py main zbucket judge matched variants cert advantage null_tests
$PY -I make_figures.py law scaling
