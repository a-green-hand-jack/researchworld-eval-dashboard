# Reproducing the analyses (experiment-repo)

Everything below runs from the repository root. All scripts use `python3 -I` (isolated), one BLAS thread per process
(`OMP_NUM_THREADS=OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=1`), and are resumable (a finished `rec_rep*.parquet` is skipped).

## Environment
- Host CPU: Intel Xeon Gold 6230 @ 2.10 GHz, 2 sockets × 20 cores (40 CPUs, shared with other jobs); host memory 256 GB.
  Each job here was limited to 2 CPUs (`local-compute`), 0.1–0.8 GB resident. No GPU.
- Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, scikit-learn 1.9.1, pyarrow 26.0.0.
- Data: `data/*.parquet` built by `src/build_*.py`, `src/data_mteb.py`; provenance and licences in `data/SOURCES.md`
  (MTEB `embeddings-benchmark/results` at commit 6dabbcc: CC0-1.0, as verified by the task material; Open LLM Leaderboard v2 and LiveBench datasets: no licence on the dataset card;
  HELM Lite / HELM MMLU: no data licence stated, HELM code Apache-2.0; the delivered `code/` redistributes only the MTEB tables; the LLM matrices are rebuilt with `src/build_*.py` from the pinned sources in `data/SOURCES.md`).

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
| H1/H5 forecast vs measured | `python3 -I exp/analyze_h1.py A1` | `results/<M>/h1*.csv/json` |
| d3 finite-M forecast on fresh seed 4242 (H5') | `python3 -I exp/e1_d3.py {g1,g2,g3} KINDS REPS results/E1d3 [SEED]` (g1 one,block,power; g2 pow0.8,pow2.5,uneq; g3 N=24,96 block,power; 20 reps, g3 10); `python3 -I exp/analyze_e1d3.py` | `results/E1d3/{d3_*.parquet,cells.csv,summary.json,failing.csv}` |
| k* with the d3 forecast (post-hoc, idea-review #8) | `exp/e6d3.sh S` (S = A1 A2 HELMMMLU HELMLITE OLMB6 OLMB40; E6 re-run with a `d3_rmse` column, old columns reproduced exactly) ; `python3 -I exp/analyze_e6d3.py` ; `python3 -I exp/analyze_kstar_synth.py` (on `results/E1d3`) | `results/E6d3/{S/*.parquet,kstar_units.csv,stopping_error.csv}`, `results/E1d3/{kstar_units,kstar_summary,qk_domain}.csv` |
| d3 stress grid g4 (t4 latents; rank-misspecified) | `python3 -I exp/e1_d3.py g4 power_t4,pow0.8r24 20 results/E1d3 4242` (one job per kind) | `results/E1d3/d3_g4_*.parquet` |
| H6 inside the k* rule, A1/A2 family folds (post-hoc, idea-review #8 item 1) | `exp/e6h6.sh S R` (S = A1 A2, R = 0..4; reproduces the E6d3 family splits, asserts against `results/E6d3`) ; `python3 -I exp/analyze_e6h6.py` | `results/E6h6/` |
| k grid to 40 and floor-relative tolerances, synthetic (idea-review #8 item 3) | `E1D3_KS=1,2,3,5,8,12,20,30,40 python3 -I exp/e1_d3.py GRID KINDS REPS results/E1d3x 4242` (grids as for `results/E1d3`, one job per kind) ; `python3 -I exp/analyze_kstar_ext.py` | `results/E1d3x/` |
| Synthetic family-shift worlds, H6 vs same-fold conformal (idea-review #8 item 2) | `python3 -I exp/e9_shift_synth.py KIND 6 results/E9 9090 R0` (KIND = power block pow0.8 power_t4, R0 = 0 and 6) ; `python3 -I exp/analyze_e9.py` | `results/E9/` |
| H7 on the real matrices (idea #9, amendment 5): E6h6 inner folds for HELM MMLU/Lite, OLMB40/6; E6d3p = the E6d3 family-held-out greedyA+FA units re-run with the pooled test RMSE (`test_rmse_pool`); interval analysis. Headline statistic: pooled RMSE for forecast, truth and tolerance | `exp/e6h6.sh S R` (S = HELMMMLU HELMLITE OLMB40 OLMB6, R = 0..4) ; `exp/e6d3p.sh S` (S = the six matrices; `e6_shift.py --family_greedyA`, reproduces E6d3 `d3_rmse` / `test_rmse_mean` exactly) ; `python3 -I exp/analyze_h7_real.py` (pooled, headline), `--stat mean --tag _mean` (mean-of-per-model RMSE sensitivity), `--cap 60 --tag _cap60` -> `results/E6h6/h7_{units,summary,gap}{,_mean,_cap60}.csv`; flatness columns `flat_log2`, `slope_loglog`, `frac_flat_le1` |
| k* stopping rules on the pooled estimand (paper-repo #10): naive, d3, rho-hat x d3, conformal q90; log2(k_rule/k_true) with clustered CI | `python3 -I exp/analyze_kstar_pooled.py` (after `analyze_h7_real.py`) -> `results/E6h6/kstar_pooled.csv`; figdata copy by `python3 -I exp/export_figtab.py --only h7_real` (also writes `h7_real_headline.csv`, `h7_synth_summary.csv`) |
| H7 synthetic family-shift world (idea #9; F families, oracle curves, s grid, M/F sweeps) | `python3 -I exp/e10_h7_synth.py partIof20 100 results/E10` (I = 0..19), `E10_LITERAL=1 ... literal 100 results/E10L`; `python3 -I exp/analyze_h7_synth.py results/E10 results/E10L` -> `results/E10/h7_synth_*.csv` |
| Calibration of s to the real matrices (idea #9 amendment 2a) | `E10_N=<N of the matrix> python3 -I exp/e10_h7_synth.py cal_<MATRIX> REPS results/E10cal 7171 REP0` (N: A1 202, A2 30, HELMMMLU 57, HELMLITE 10, OLMB40 40, OLMB6 6); `python3 -I exp/analyze_h7_cal.py` |
| H1' d3 vs naive on real matrices | `python3 -I exp/analyze_h1.py S` (all matrices) ; `python3 -I exp/analyze_h1prime.py` | `results/H1prime/{summary,by_k,by_fold,shift_diagnostic}.csv` |
| H1' random-fold diagnostic (shift) | `python3 -I exp/run_cv.py …` with random folds into `results/H1rand/<M>`; `python3 -I exp/analyze_h1.py S --dir results/H1rand` | `results/H1rand/*` |
| H6 shift multiplier (post-hoc; inner leave-family-out rho_hat x d3) | `python3 -I exp/h6_shift.py S` (S = A1 A2 HELMMMLU HELMLITE LIVEBENCH OLMB6 OLMB40; needs `results/S/fit_rep*_fold*.npz` and `rec_rep*.parquet`); `python3 -I exp/analyze_h6.py` | `results/H6/{S/*.parquet, rho.csv, gap.csv, gap_by_k.csv, stopping.csv, stopping_summary.csv}` |
| E0 leakage, E2 groups & cost | `exp/e2.sh 0 4` then `exp/e2b.sh 0 4`; `python3 -I exp/analyze_e2.py` | `results/E2/*.csv` |
| Aggregation ablation | `exp/e_agg.sh 0 4`; `python3 -I exp/analyze_agg.py` | `results/E2/agg_paired.csv` |
| E6 shift and stopping rules | `exp/e6.sh`; `python3 -I exp/analyze_e6.py` | `results/E6/*.csv` |
| E7 LLM matrices | `exp/e7.sh 0 4` | `results/{HELMMMLU,HELMLITE,LIVEBENCH,OLMB6,OLMB40}` |
| E8 history size / missingness | `exp/e8.sh`; `python3 -I exp/analyze_e8.py` | `results/E8/*` |
| Greedy vs optimum, restricted eigenvalue, stability | `python3 -I exp/e_opt.py A2 0` (and A1) | `results/<M>/{opt,stability}_rep0.csv` |
| H3, H3r, H3k, H3c nonlinear imputers | `exp/e_h3.sh 0 4`, `exp/e_h3r.sh 0 4`, `exp/e_h3k.sh 0 4`, `exp/e_h3c.sh A1 0 4` / `A2 0 4`; `python3 -I exp/analyze_h3.py` | `results/H3*/…` |
| Setting B (sparse MTEB) | `exp/loop.sh B R R --kgrid 1,2,3,5,8,12,20 --rank_nfold 2 --n_random 30 --n_random_decision 5 --no_cluster --selectors greedyA,greedyAcomp,greedyGauss,covered,central,pivqr,fwdreg` (R = repetition) | `results/B/` |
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
| Setting B | ≈ 24–34 min per fold (median 29; 15 folds = 3 reps x 5 folds) | three reps (R = 0, 1, 2), final |
Times are wall-clock on a loaded host and are upper bounds for the single-process cost.
