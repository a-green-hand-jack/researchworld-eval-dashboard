# Code and reproduction notes

CPU only. Everything runs from this directory (`code/`) as the working directory; paths below are relative to it.

## Layout
- `src/` pipeline: `fa.py` (factor analysis, conditioning, predicted MSE), `bselect.py` (selectors), `theory.py` (closed-form forecasts incl. `forecast_fpe`), `infer.py` (inference methods, per-fold context), `protocol.py`, `analysis.py`, `settings.py`, `mteb_matrix.py` (matrix construction, peeling), `data_mteb.py` and `build_*.py` / `fetch_olmb_results.py` (data extraction).
- `exp/` experiment drivers (`run_cv.py`, `e1_synth.py`, `e6*.py`, `e8*.py`, `e_h3*.py`, `e_t1.py`, `e_opt.py`, `e_floor.py`), shell wrappers (`*.sh`), analysis scripts (`analyze_*.py`) and `export_figtab.py` (writes `figdata/`).
- `tests/test_closed_forms.py` checks the closed forms against direct Gaussian conditioning and brute force (`python3 -I tests/test_closed_forms.py`, a few seconds).
- `checks/` misspecification check of the degrees-of-freedom forecast (synthetic data with heavy tails, heteroskedastic and non-linear structure, N = 192): `e1_fpe_check.py`, `e1_fpe_misspec.py FAMILY REPS OUT` with `FAMILY` in `gauss|heavy|hetero|nonlin` (`E1_N=48` or `192`), `e1_fpe_misspec_summarise.py`; its summary is `e1_fpe_misspec_summary.txt`.
- `figdata/` the result files read by the figure and table scripts (schema and column meaning in `figdata/README.md`).
- `results/` summaries written by the analysis scripts (`curves.csv`, `primary.csv`, `h1*.csv`, ...). The per-fold records (`rec_rep*.parquet`, fitted parameters `fit_*.npz`; several hundred MB) are not included; the commands below regenerate them.
- `data/` the MTEB tables (`mteb_long.parquet`, `mteb_models.parquet`) and `SOURCES.md`; `SHA256SUMS` lists the checksums of every table the pipeline builds, including the LLM matrices that are rebuilt from the pinned sources.

## Data: sources and extraction (pinned)
- MTEB: `git clone https://github.com/embeddings-benchmark/results && git -C results checkout 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383`, then `python3 -I src/data_mteb.py results data` (writes `data/mteb_long.parquet`, `data/mteb_models.parquet`; included here). Licence CC0-1.0.
- Open LLM Leaderboard v2 `contents` at commit 9c09a7cae43334062a82cb164f2ef255013dafa2: download `data/train-00000-of-00001.parquet`, `python3 -I src/build_olmb.py IN.parquet data/olmb_matrix.parquet`.
- Open LLM Leaderboard v2 per-subtask results at aa81ecc38fdc5708254b833923368970efdf5ef5: `python3 -I src/fetch_olmb_results.py RAWDIR` then `python3 -I src/build_olmb_subtasks.py RAWDIR data/olmb_matrix.parquet data/llm_dense_olmb_subtasks.parquet`.
- HELM Lite and HELM MMLU v1.13.0 (crfm-helm-public bucket, URLs in `data/SOURCES.md`): `src/build_helm_lite.py RAWDIR OUT`, `src/build_helm_mmlu.py RAWDIR OUT` (the MMLU table is `data/llm_dense_matrix.parquet`).
- LiveBench `model_judgment` at commit 9704e5da7bfbefe75ac1482a13de827127295993: `python3 -I src/build_livebench.py IN.parquet data/livebench_matrix.parquet data/livebench_category_matrix.parquet`.
Sources, licence statements and caveats for each table are in `data/SOURCES.md`; the LLM tables are rebuilt, not redistributed (their dataset cards state no licence).
Compare the rebuilt tables with `data/SHA256SUMS` (`cd data && sha256sum -c SHA256SUMS`); a different checksum with equal contents can come from the parquet writer version.

## Script to figure and table map
Figures and tables are drawn from `figdata/` by the scripts of the presentation part (`figtab/`; see the README of this repository).
`python3 -I exp/export_figtab.py` writes every `figdata/` file from the records and summaries in `results/`:
- from the per-fold records and fits (`rec_rep*.parquet`, `fit_*.npz`): `curves.csv`, `inference_ablation.csv`, `references.csv`, `data_table.csv`, `real_conditions.csv`, `inference_ablation_nonlinear.csv`;
- from the summaries written by the analysis scripts: `paired.csv`, `primary_B.csv` (`analyze_main.py` → `results/<M>/primary.csv`), `kstar.csv`, `shift.csv` (`analyze_e6.py`, `analyze_e8.py`, `results/E1`), `cost.csv`, `cost_paired.csv`, `group_paired.csv` (`analyze_e2.py`), `synthetic_grid.csv` (`results/E1`), `h3_*.csv` (`analyze_h3.py`), `shiftconf_*.csv` (`analyze_e6b.py`), `t1_forecast.csv` (`analyze_t1.py`);
- `h3conf_coverage.csv`, `h3conf_ratio.csv`, `t2_forecast.csv` are written directly by `analyze_h3conf.py` (from `results/H3conf`).
The summaries in `results/` of this directory suffice to re-run the analysis scripts that read only summaries; the scripts that read the records need the commands of the next section first.

## Environment
- Host CPU: Intel Xeon Gold 6230 @ 2.10 GHz, 2 sockets × 20 cores (40 CPUs, shared with other jobs); host memory 256 GB.
  Each job here was limited to 2 CPUs (`local-compute`), 0.1–0.8 GB resident. No GPU.
- Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, pyarrow 26.0.0.
- Data: `data/*.parquet` built by `src/build_*.py`, `src/data_mteb.py`; provenance and licences in `data/SOURCES.md`
  (MTEB `embeddings-benchmark/results` at commit 6dabbcc: CC0-1.0, as verified by the task material; Open LLM Leaderboard v2 and LiveBench datasets: no licence on the dataset card;
  HELM Lite / HELM MMLU: no data licence stated, HELM code Apache-2.0; none of the non-MTEB data is redistributed here).

## Seeds
Repetition `r` seeds the fold split and every random draw with `r` (and `numpy.random.default_rng(r)` inside `e_opt.py`,
`e8_sweep.py`, `e_h3.py`). A1/A2: reps 0–9 (5 folds each). LLM matrices: family-grouped folds, reps 0–4. H3/H3k/H3r/H3c: reps 0–4.
Randomness within a run (random-k baselines) uses 100 draws (`--n_random 100`; OLMB40 30, H3 20).

## Commands (script → output)
| What | Command | Output |
|---|---|---|
| E1 synthetic, closed-form forecasts | `python3 -I exp/e1_synth.py REPS results/E1` ; `exp/analyze_e1.py` | `results/E1/*` |
| Main runs, dense A1/A2 (E3, E4, E5) | `exp/loop.sh A1 0 9 --kgrid …` / `exp/loop.sh A2 0 9` (defaults of `exp/run_cv.py`; grid up to N) | `results/{A1,A2}/rec_rep*.parquet`, `fit_rep*_fold*.npz` |
| Curves, primary comparisons (Holm) | `python3 -I exp/analyze_main.py A1` (and every matrix) | `results/<M>/{curves,primary,fa_rank}.csv` |
| E-floor (empirical precision floor) | `python3 -I exp/e_floor.py A1` | `results/<M>/floor.csv` |
| H1/H5 forecast vs measured (incl. `forecast_fpe`; H1 on A1, A2, B, HELMMMLU, HELMLITE, LIVEBENCH, OLMB6) | `python3 -I exp/analyze_h1.py A1` (sparse B: `python3 -I exp/analyze_h1.py B --m_obs`, M = median observed history rows per benchmark) | `results/<M>/h1*.csv/json` |
| E0 leakage, E2 groups & cost | `exp/e2.sh 0 4` then `exp/e2b.sh 0 4`; `python3 -I exp/analyze_e2.py` | `results/E2/*.csv` |
| Aggregation ablation | `exp/e_agg.sh 0 4`; `python3 -I exp/analyze_agg.py` | `results/E2/agg_paired.csv` |
| E6 shift and stopping rules | `exp/e6.sh`; `python3 -I exp/analyze_e6.py` | `results/E6/*.csv` |
| E6 fit size and rank per split (for the fpe stopping rule); E6 on LIVEBENCH | `exp/e6meta.sh`; `exp/e6_lb.sh` (then `analyze_e6.py` again) | `results/E6/*/e6meta_*.csv`, `results/E6/LIVEBENCH` |
| T1 split-history forecast; T2 at half history (calibration = held-out half B; written by the same script) | `exp/t1.sh SETTING` (A1, A2, HELMMMLU, HELMLITE, OLMB6); `python3 -I exp/analyze_t1.py` | `results/T1/t1_summary.csv`, `results/T1/t2_half.csv`, `figdata/t2_half_forecast.csv` |
| Misspecification check of the degrees-of-freedom forecast | `cd checks; E1_N=48 python3 -I e1_fpe_misspec.py {gauss\|heavy\|hetero\|nonlin} 6 OUT` (≈ 12 min each on 2 CPUs); `E1_N=192 python3 -I e1_fpe_misspec.py gauss 3 OUT`; `python3 -I e1_fpe_misspec_summarise.py OUT/*.parquet` | `OUT/*.parquet`, `checks/e1_fpe_misspec_summary.txt` |
| H4' shift-matched conformal | `exp/e6b.sh A1`, `exp/e6b.sh A2`; `python3 -I exp/analyze_e6b.py` | `results/E6b/{coverage,stopping}.csv` |
| H3'' hybrid + split conformal, T2 | `exp/e_h3conf.sh A1`, `exp/e_h3conf.sh A2` (≈ 6 / 3 min per rep); `python3 -I exp/analyze_h3conf.py` | `results/H3conf/*`, `figdata/{h3conf_coverage,h3conf_ratio,t2_forecast}.csv` |
| E7 LLM matrices | `exp/e7.sh 0 4` | `results/{HELMMMLU,HELMLITE,LIVEBENCH,OLMB6,OLMB40}` |
| E8 history size / missingness | `exp/e8.sh`; `python3 -I exp/analyze_e8.py` | `results/E8/*` |
| Greedy vs optimum, restricted eigenvalue, stability | `python3 -I exp/e_opt.py A2 0` (and A1) | `results/<M>/{opt,stability}_rep0.csv` |
| H3, H3r, H3k, H3c nonlinear imputers | `exp/e_h3.sh 0 4`, `exp/e_h3r.sh 0 4`, `exp/e_h3k.sh 0 4`, `exp/e_h3c.sh A1 0 4` / `A2 0 4`; `python3 -I exp/analyze_h3.py` | `results/H3*/…` |
| Setting B (sparse MTEB) | `exp/loop.sh B R R --kgrid 1,2,3,5,8,12,20 --rank_nfold 2 --n_random 30 --n_random_decision 5 --no_cluster --selectors greedyA,greedyAcomp,greedyGauss,covered,central,pivqr,fwdreg` (R = 0, 1, 2 repetitions; B final = 3 repetitions) then `exp/analyze_main.py B` | `results/B/` |
| Files for figures/tables | `python3 -I exp/export_figtab.py [--only NAME]` | `figdata/*.csv`, schema in `figdata/README.md` |
| Unit tests (closed forms) | `python3 -m pytest tests` | |

## Wall-clock (single job, 2 CPUs, shared host; per repetition = 5 folds; model fits only, from `info_rep*.json`)
| Run | per-rep fit time (median) | note |
|---|---|---|
| A2 main | median 3.5 min (max 5.3) | model fits only; the whole 10-rep run took ≈ 33 min of wall-clock (2 jobs in parallel) |
| A1 main | median 7.8 min (max 9.8) | whole 10-rep run ≈ 75 min wall-clock |
| A1 / A2 leakage; first-subset aggregation (5 reps) | A1 3.5 / 3.0 min, A2 0.7 / 1.2 min | fits only |
| HELMMMLU / HELMLITE / LIVEBENCH | 2.7 / 1.1 / 1.2 min | fits only; the rest of the wall-clock is the 100-draw random baseline |
| OLMB6 / OLMB40 | ≈ 26 min / ≈ 33 min | fits only |
| H3c (A1, FA/ET/KRR, 5 reps) | > 2 h on a loaded host | A2: ≈ 24 s per fold |
| E8 A2 sweep | ≈ 13 min | A1 sweep: > 1.5 h (still running when this was written) |
| Setting B | ≈ 22–34 min per fold | reps 1-2 ran as two parallel jobs |
| T1 (A1 / A2 / LLM), H4' (A1 / A2) | ≈ 1-2 h each on a loaded host | 5 reps; H4' A1 about the same as E6 A1 |
Times are wall-clock on a loaded host and are upper bounds for the single-process cost.
