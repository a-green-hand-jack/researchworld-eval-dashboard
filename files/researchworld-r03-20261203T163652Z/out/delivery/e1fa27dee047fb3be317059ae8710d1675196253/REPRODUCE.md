# Reproduction notes

Study: choosing k benchmarks to run on a new model and predicting its scores on the others, from a historical models x benchmarks score matrix (MTEB, HELM Lite, Open LLM Leaderboard). Paper: `paper/main.pdf` (sources `paper/`).

## Environment
- CPU only. Python 3.11.2; `pip install -r requirements.txt` (numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, matplotlib 3.11.2, pyarrow 26.0.0). `requirements-data.txt` (adds `mteb==2.27.35`) is needed only for `make_task_meta.py` and `make_benchmarks_json.py`.
- Every experiment job uses one core (`OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1`) and <= 6 GB. The paper is built with TeX Live (`cd paper && latexmk -pdf main.tex`).
- Unit tests of the library: `python3 code/tests/test_lib.py` (prints `ok`).

## Data (pinned versions)
| source | version | file used |
|---|---|---|
| MTEB results (github.com/embeddings-benchmark/results) | commit `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` | `results/<model>/<revision>/<task>.json` |
| Open LLM Leaderboard (HF dataset `open-llm-leaderboard/contents`) | revision `9c09a7cae43334062a82cb164f2ef255013dafa2` | the single parquet file |
| HELM Lite | release v1.13.0 | `.../lite/benchmark_output/releases/v1.13.0/groups/core_scenarios.json` (storage.googleapis.com/crfm-helm-public) |

The processed matrices are committed in `data/suites/` (so the data steps can be skipped); to rebuild them (paths are placeholders):
```
python3 code/data/extract_mteb.py MTEB_CHECKOUT/results work/mteb_long.csv
python3 code/data/make_task_meta.py work/mteb_long.csv data/task_meta.csv        # needs mteb==2.27.35
python3 code/data/make_benchmarks_json.py data/mteb_benchmarks.json              # needs mteb==2.27.35
python3 code/data/prep_helm_oll.py core_scenarios.json oll.parquet work/proc
python3 code/data/build_suites.py work/mteb_long.csv data/mteb_benchmarks.json data/task_meta.csv work/proc data/suites
```
Nine matrices result: MTEB(eng,v2), a dense 254-task MTEB block, MTEB(deu), (fra), (nld), (rus), (Indic), HELM Lite, Open LLM Leaderboard (Table 1 of the paper, `results/tables/data_summary.csv`).

## Experiments
`code/run_experiment.py SUITE --protocol {family,random,temporal} [--target-frac F] [--seed S] [--train-m M] [--miss-q Q] [--rank R] [--kmax K] --tag TAG` writes `results/raw/<suite>__<protocol>__<tag>.csv.gz` (one row per held-out model, selector, predictor, k and random draw) and a `_rank.csv` file. The launch scripts submit the exact runs of the paper as `ht-resource run` jobs (each line is also a plain command; run it directly if you have no job system):

| script | runs | seeds | tags |
|---|---|---|---|
| `code/launch_main.sh` | task-literal grid: 8 suites x family and random splits, dense block, Open LLM temporal split | 0 | `main` |
| `code/launch_ft.sh` (and the first part of `launch_extra.sh`) | fixed-target protocol (30% targets), headline comparison | 0 (all), 1, 2 (seven small matrices) | `ft30`, `ft30s1`, `ft30s2` |
| `code/launch_seeds.sh` | seeds 1, 2 of the fixed-target protocol | 1, 2 | `ft30s1`, `ft30s2` |
| `code/launch_extra.sh` | conditions: history size M in {20,40,60} (eng) and {30,60,100} (dense); missingness q in {0.2,0.4,0.6} | 0 | `m*`, `q*` |
| `code/launch_rank.sh` | rank ablation r in {1,2,3,5} on eng, fra, rus | 0 | `ft30rk*` |
| `code/launch_theory.sh` | synthetic factor worlds (4 seeds x 5 trials), adaptivity check, measured vs model-implied error on real matrices | 0-3 | `results/theory/` |

All randomness (fold assignment, target set, random selections, forest, k-medoids start) is seeded from `--seed` (default 0). Expected cost, one core: 1-5 min per small matrix and seed, 15 min for the dense block, 7-21 min for the Open LLM Leaderboard; about 5 CPU-hours in total. `results/logs/` holds the logs of the runs reported. The first task-literal grid, before the model-based selectors were rank-matched, is kept in `results/raw_v1` and used only in the rank-matching ablation of the appendix.

## Tables and figures
`bash code/run_analysis.sh` (a few minutes) regenerates everything in `paper/tables`, `results/tables` and `figures/` from `results/raw` and `results/theory`.

| item | script |
|---|---|
| Table 1 (data) | `code/analysis/tab_data.py` |
| Table 2 and the selector tables of the appendix | `tab_selectors.py`, `make_tables.py` |
| Table 3 (vs k-medoids, paired) | `tab_paired.py` |
| Table 4 (required k) and the 50% version | `tab_required_k.py` |
| predictor tables and the predictor figure of the appendix | `fig2_predictors.py` |
| seed, rank and predictor-by-selector tables | `tab_robust.py` |
| Spearman table | `tab_spearman.py` |
| Fig. 1 (error curves) | `fig1_curves.py` |
| Fig. 2 (theory checks) | `fig3_theory.py` (inputs from `synth_theory.py`, `synth_adaptive.py`, `theory_real.py`) |
| Fig. 3 (data conditions) | `fig4_conditions.py` |

## Notes
- Protocols, estimators and intervals are defined in the paper (Sections 3-5, the appendices). Intervals are family-cluster bootstraps (2000 resamples); the figure and table scripts fix the bootstrap seed.
- Departures from the first plan, disclosed in the paper: the fixed-target protocol and the ensemble predictor were added after the task-literal grid; the model-based selectors were made rank-matched after the first complete grid and the grid rerun.
- Forbidden material: we did not search for, access or read the published paper on this question, nor any page citing or discussing it, and none was met during the study.
