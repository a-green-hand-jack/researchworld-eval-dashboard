# Code: benchmark selection and score imputation for a new model

Everything in `results/` is produced by the scripts here. Python 3.11, numpy 2.4.6, scipy 1.17.1, pandas 3.0.6,
scikit-learn 1.9.1, pyarrow 26.0.0 (CPU only). `mteb` 2.28.2 is needed only by `task_meta.py` (task type / suite
membership metadata, no scores); its output is stored as `results/boards/mteb_task_meta.csv`. All scripts run as
`python3 -I code/src/<script>.py ...` from the repository root.

## Layout
| path | role |
| --- | --- |
| `fetch_data.sh` | pinned downloads (MTEB results commit `6dabbcc…`, Open LLM LB `9c09a7c…`, LiveBench `9704e5d…`, HELM Lite v1.13.0). Raw data (≈3 GB) is not in the repository. |
| `src/build_mteb.py` | MTEB results checkout → long table `mteb_long.parquet` (model, task, score×100) |
| `src/task_meta.py` | task type / suite membership from the `mteb` package (metadata only) |
| `src/build_boards.py`, `src/build_llm_boards.py` | boards (dense model×benchmark matrices) + task categories + model families → `results/boards/` |
| `src/core.py` | numerics: parallel analysis, EM factor analysis, CV rank, whitened coherence, selectors, imputers, T1/T2 helpers |
| `src/protocol.py`, `src/run_board.py` | nested leave-family-out / leave-one-model-out evaluation → `results/raw/<board>__<split>_s<seed>/` |
| `src/small_boards.py` | exhaustive T×S study on boards with N ≤ 10 → `results/raw/<board>__small.parquet` |
| `src/synth.py` | synthetic checks of T1–T5 → `results/synth/` |
| `src/c1p_train_scores.py` | training-side nested error of the QR / reliability / wrapper designs (C1′ comparator) → `results/train_side/<run>.csv` |
| `src/m_sweep.py`, `src/m_sweep_analyze.py` | E7 training-size sweep on mteb_eng → `results/raw/msweep/`, `results/summary/m_sweep.csv` |
| `src/analyze.py`, `src/analyze2.py` | bootstrap summaries, paired contrasts, k_G tables, decisions → `results/summary/` |
| `docs/protocol.md` | the protocol as run; `../results/README.md` says what each delivered file is computed on |

## Reproduce
```
sh code/fetch_data.sh /hutian/data
python3 -I code/src/build_mteb.py /hutian/data/mteb_raw/results-6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 /hutian/data/mteb_long.parquet
python3 -I code/src/build_boards.py /hutian/data results/boards      # mteb_eng, mteb_mult, mteb_eng_clean
python3 -I code/src/build_llm_boards.py /hutian/data results/boards  # open_llm, livebench, helm_core, helm_fine
# evaluation runs (seeds 1..S; seed 0 was a pilot used to choose the CV-rank variant and is not in any table)
R="python3 -I code/src/run_board.py"   # OUT_DIR is results/raw; the run directory is <board>__<split>[__category]<tag>
for s in 1 2 3 4; do $R mteb_eng results/raw --split-type lfo  --n-splits 5 --seed $s --tag _s$s; done
for s in 1 2;     do $R mteb_eng results/raw --split-type lomo --n-splits 5 --seed $s --tag _s$s; done
for s in 1 2;     do $R mteb_eng_clean results/raw --n-splits 5 --seed $s --tag _s$s; done
for s in 1 2 3 4; do $R mteb_mult results/raw --n-splits 4 --seed $s --tag _s$s; done
for s in 1 2;     do $R helm_fine results/raw --n-splits 6 --seed $s --tag _s$s; done
$R mteb_eng results/raw --mode category --n-splits 14 --seed 1 --tag _s1
for b in helm_core livebench open_llm; do python3 -I code/src/small_boards.py $b results/raw; done   # output <board>__small.parquet
python3 -I code/src/synth.py results/synth --seed 0
for d in results/raw/{mteb_eng,mteb_eng_clean,mteb_mult,helm_fine}__lfo_s*; do   # one job each, 1 CPU, 3-15 min
  python3 -I code/src/c1p_train_scores.py $d results/train_side/$(basename $d).csv; done
for M in 24 40 60; do for d in 1 2 3 4; do python3 -I code/src/m_sweep.py mteb_eng $M $d results/raw/msweep; done; done   # ~2 min each
python3 -I code/src/m_sweep_analyze.py results/raw/msweep results/summary/m_sweep.csv
python3 -I code/src/analyze.py results/raw results/summary --boot 500
python3 -I code/src/analyze2.py results/raw results/synth results/summary
```
Seeds: board/split seeds as listed (numpy `default_rng`); the bootstrap seed is fixed inside `analyze.py`. Draw counts: 200
random-selector orders per split (`--d-slow` = 50 draws for the expensive selector×imputer cells, see `protocol.py`), 500 bootstrap
resamples of families. Runtimes on the job host (wall): each `run_board` job 240–580 s, `small_boards` 23–360 s,
`synth` ≈140 s, `analyze.py` ≈15 s, `analyze2.py` ≈10 s. Jobs have no network: do the downloads and board builds in the
sandbox first. Exact file paths of the boards are read from `results/boards` (default `--boards-dir`).

## Script → table / figure map (labels as in `results/README.md`)
| label | file | script |
| --- | --- | --- |
| `summary_curves` | `results/summary/summary_curves.csv` | `analyze.py` |
| `summary_paired` | `results/summary/summary_paired.csv` | `analyze.py` |
| `kG_table` | `results/summary/kG_table.csv` | `analyze.py` |
| `board_params`, `spectra`, `leverage` | `results/summary/{board_params,spectra,leverage}.csv` | `analyze.py` |
| `c4_kG`, `c5_slopes`, `t1_plugin` | `results/summary/{c4_kG_lfo_vs_lomo,c5_slopes,t1_plugin_vs_observed}.csv` | `analyze.py` |
| `small_boards_*`, `category_shift` | `results/summary/{small_boards_curves,small_boards_paired,category_shift_curves}.csv` | `analyze2.py` |
| `synthetic_cells` (+ `synthetic_*`) | `results/summary/synthetic_*.csv` | `analyze2.py` from `synth.py` |
| `decisions` | `results/summary/decisions.csv` | `analyze2.py` |
| `per_case` | `results/raw/*/per_case.parquet`, `results/raw/*__small.parquet` | `run_board.py`, `small_boards.py` |

## Forbidden-content rule
The task withholds the paper this study answers. No search for it was made and nothing of it was met in any source
used here (encounter record: none).
