#!/bin/sh
# rebuild per-run table, manifest and analysis from whatever cells exist.  Run from the root of experiment-repo (src/, configs/, results/ there) or of the delivery (code/src, code/configs, results/): `sh tools/refresh.sh` / `sh code/tools/refresh.sh`
set -e
if [ -d src ]; then C=.; else C=code; fi
# per-seed jobs (E0 w=128/256, N cells) are merged into the planned cells first
python3 $C/src/merge_cells.py results/e0_split results/main E0_wd0_w128 E0_wd0_w256
python3 $C/src/merge_cells.py results/n_split results/main $(python3 -c "import json; print(' '.join(c['name'] for c in json.load(open('$C/configs/n_cells.json'))))")
python3 $C/src/merge_cells.py results/n4_split results/main $(python3 -c "import json; print(' '.join(c['name'] for c in json.load(open('$C/configs/n4_cells.json'))))")
python3 $C/src/merge_cells.py results/n4_split results/main $(python3 -c "import json; print(' '.join(c['name'] for c in json.load(open('$C/configs/n4_ext_cells.json'))))")
python3 $C/src/merge_cells.py results/n5_split results/main $(python3 -c "import json; print(' '.join(c['name'] for c in json.load(open('$C/configs/n5_cells.json'))))")
python3 $C/src/merge_cells.py results/alpha_split results/main $(python3 -c "import json; print(' '.join(c['name'] for c in json.load(open('$C/configs/alpha_cells.json'))))")   # alpha test, Q17 (cells not yet run are skipped)
python3 $C/src/manifest.py results/main results/main_manifest.csv
python3 $C/src/summarize.py results/main results/main_runs.csv > /dev/null
python3 $C/src/analyze.py results/main_runs.csv results/analysis > results/analysis/analysis_stdout.txt
python3 $C/src/analysis2.py results/main_runs.csv results/analysis > results/analysis/analysis2_stdout.txt
python3 $C/src/analysis3.py results/main_runs.csv results/analysis > results/analysis/analysis3_stdout.txt
python3 $C/src/analysis4.py results/main_runs.csv results/analysis > results/analysis/analysis4_stdout.txt
for m in prereg hm full ext extpower; do   # N4 (the order of the runs is in design.md; prereg/hm read the existing slices and capacity cells only)
  python3 $C/src/analysis5.py results/main_runs.csv results/analysis $m > results/analysis/analysis5_${m}_stdout.txt
done
python3 $C/src/analysis6.py results/main_runs.csv results/analysis > results/analysis/analysis6_stdout.txt
# N5 (experiment-repo design.md "N5"); N5_WMEM71=64 gives the power variant with w_mem(71) fixed
python3 $C/src/analysis7.py results/main_runs.csv results/analysis restate > /dev/null
python3 $C/src/analysis7.py results/main_runs.csv results/analysis predict > /dev/null
python3 $C/src/analysis7.py results/main_runs.csv results/analysis power > results/analysis/n5_power_stdout.txt
N5_WMEM71=64 python3 $C/src/analysis7.py results/main_runs.csv results/analysis power > results/analysis/n5_power_wmem71_64_stdout.txt
python3 $C/src/analysis7.py results/main_runs.csv results/analysis hm71 > results/analysis/n5_hm71_stdout.txt
python3 $C/src/analysis7.py results/main_runs.csv results/analysis final > results/analysis/n5_final_stdout.txt
python3 $C/src/n5_separation.py results/analysis
python3 $C/src/analysis8.py results/main_runs.csv results/analysis > results/analysis/n5_plateau_stdout.txt
# robustness thresholds (Brief: every verdict under tau = .90 / .95); tau=.99 is the core
for t in 90 95; do
  GROK_TAU=$t python3 $C/src/analysis3.py results/main_runs.csv results/analysis/tau$t > results/analysis/tau$t.stdout.txt
done
# alpha test at p=71 (design.md "Alpha test at p=71", parts 1-2), Q17 follow-ups, N1 registered prediction, totals
python3 $C/src/analysis9.py results/main_runs.csv results/analysis cap > results/analysis/a9_cap_stdout.txt
python3 $C/src/analysis9.py results/main_runs.csv results/analysis power 2000 > results/analysis/a9_power_stdout.txt
python3 $C/src/analysis9.py results/main_runs.csv results/analysis rep43 > results/analysis/a9_rep43_stdout.txt
python3 $C/src/analysis9.py results/main_runs.csv results/analysis tfit > results/analysis/tfit_slope_estimators_stdout.txt
if python3 -c "import sys,pandas as pd; sys.exit(0 if pd.read_csv('results/main_runs.csv').cell.str.startswith('A71add').any() else 1)"; then
  python3 $C/src/analysis9.py results/main_runs.csv results/analysis final > results/analysis/a9_final_stdout.txt
fi
python3 $C/src/n1_registered_prediction.py results/main_runs.csv results/analysis/n1_registered_prediction.csv > /dev/null
python3 $C/src/cpu_hours.py results/main_runs.csv results/analysis > /dev/null
# alpha manipulation pricing (simulation only; reads n5_plateau_slices.csv) and the post hoc p=97 contrasts
python3 $C/src/alpha_power.py results/analysis 300 > results/analysis/alpha_power_stdout.txt
python3 $C/src/alpha_p97_contrasts.py results
# post hoc sensitivity of the alpha test (experiment-repo#20 items 1-2): grid range of D_hat, template curvature x0.5 / x2
python3 $C/src/analysis10.py results/main_runs.csv results/analysis grid 600 > results/analysis/a10_grid_stdout.txt
python3 $C/src/analysis10.py results/main_runs.csv results/analysis curv 500 0.5 > results/analysis/a10_curv_0.5_stdout.txt
python3 $C/src/analysis10.py results/main_runs.csv results/analysis curv 500 2.0 > results/analysis/a10_curv_2.0_stdout.txt
# review 16 (experiment-repo#20): location statistics, shape sensitivity, sampling behaviour of the least-squares shift
python3 $C/src/analysis10.py results/main_runs.csv results/analysis loc > results/analysis/a10_loc_stdout.txt
python3 $C/src/analysis10.py results/main_runs.csv results/analysis skew 2000 > results/analysis/a10_skew_stdout.txt
python3 $C/src/analysis10.py results/main_runs.csv results/analysis lssim 1000 > results/analysis/a10_lssim_stdout.txt
python3 $C/src/analysis10.py results/main_runs.csv results/analysis lsskew 2000 > results/analysis/a10_lsskew_stdout.txt
# not regenerated on purpose: n4_power_simulation.csv, n4_power_simulation_verdicts.csv (N4 power table as registered before any N4 cell existed: `analysis5.py ... power` reads the then-existing noise, so a re-run on today's data would overwrite a registration; commit in design.md N4); n5_power_simulation_grid9.csv, n5_power_simulation_runs_grid9.csv (the 9-width power table of 37b8486, kept beside the 10-width one; design.md N5 addendum 1)
