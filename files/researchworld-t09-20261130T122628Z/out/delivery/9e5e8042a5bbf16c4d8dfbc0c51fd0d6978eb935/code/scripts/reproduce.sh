#!/bin/bash
# Regenerates every number of the study: data -> experiments -> analyses -> merged tables.
# usage: scripts/reproduce.sh [parallel]   (default 4 processes; ~11 CPU-hours in total, see README "Expected runtime")
set -e
cd "$(dirname "$0")/.."
P=${1:-4}
python3 scripts/fetch_data.py                       # downloads and verifies the two real graphs into data_raw/
for e in e01_sampling_law:4 e02_bias_floor:12 e03_map:8 e04_design:12 e05_graphs:3 e06_wrong_graph:3 e08_intervals:12 e09_scale:20 e07_learners:12 e10_real_gcr:10 e11_draws:8 e12_draws_design:12 e13_oos:8 e13b_n32000:8 e14_learner_n:18 e15_degree:20; do
  bash experiments/run_exp.sh "${e%%:*}" "${e##*:}" "$P"   # parts already present in results/<exp>/ are skipped
done
bash experiments/run_exp.sh e05b_hubs 6 "$P"
for a in a01_h1 a02_h2 a03_map a04_design a05_graphs a06_wrong_graph a07_learners a08_intervals a09_meta a10_diag a11_schematic a12_variance a13_scale a14_views a15_real_gcr a16_graph_draws a17_predict_oos a17_oos a18_e14_e15 a19_e15_vs_prediction a20_e13_followup a21_oracle_bias_theory; do
  python3 -W ignore analysis/$a.py > /dev/null
done
python3 -W ignore analysis/build_tables.py
