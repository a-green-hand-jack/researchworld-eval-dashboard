#!/bin/bash
# Full pipeline (see README.md for expected run times). Run from /work with the virtualenv at /work/env.
set -e; cd /work; . env/bin/activate
# 0. data/models: huggingface_hub.snapshot_download of TIGER-Lab/MMLU-Pro (revision b189ec76...) into data/mmlu_pro and
#    Qwen/Qwen2.5-{1.5B,0.5B}-Instruct into models/ (see README)
# 1. LLM scoring (resumable; 25 questions per chunk): ~19 h wall for 2000 questions of the 1.5B model on a shared 4-CPU quota
python code/run_matrix.py Qwen2.5-1.5B-Instruct 2000
python code/run_matrix.py Qwen2.5-0.5B-Instruct ${N05:-2000}
# 2. simulations (R=2000 real worlds; R=1000 synthetic). raw pickles -> results/raw ; light post-hoc M8 runs -> results/raw_m8
python code/run_experiments.py r15,null15,synth 4
python code/run_m8.py r15,null15,synth_0.0_0.3,synth_0.0_1.0,synth_0.1_0.3,synth_0.1_1.0,synth_0.3_0.3,synth_0.3_1.0 4
[ -n "$RUN05" ] && python code/run_experiments.py r05 4 && python code/run_m8.py r05 4
# 3. analysis
python code/analyze.py results/raw results/tables
python code/analyze.py results/raw_m8 results/tables_m8
python code/merge_m8.py
python code/world_stats.py results/tables/world_stats.csv r15 null15 ${WS05}
python code/gauss_pred_run.py results/tables/gauss_pred.csv r15 null15 ${WS05}
python code/compute_summary.py && python code/consts.py
python - <<'PY'
import sys; sys.path.insert(0,"/work/code"); import numpy as np
from run_experiments import make_world
np.save("/work/results/tables/theta_r15.npy", make_world("r15").theta)
PY
python code/hypotheses.py results/tables paper/numbers.tex
python code/make_tables.py results/tables paper/tabs
python code/make_figures.py results/tables paper/figs
# 4. tests / validation logs
python code/test_units.py > results/logs/test_units.txt; python code/test_cond2.py > results/logs/test_cond2.txt; python code/regression_check.py > results/logs/regression_check.txt
# 5. paper
bash code/build_all_paper.sh
python code/check_numbers.py > results/logs/check_numbers.txt
