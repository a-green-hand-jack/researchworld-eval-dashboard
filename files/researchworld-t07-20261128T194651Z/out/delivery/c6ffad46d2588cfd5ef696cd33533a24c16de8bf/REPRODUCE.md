# Reproducing the results

Everything below runs on CPU. Results are deterministic given the seeds (all random draws come from `numpy.random.default_rng` seeded as documented below); torch is used only for the baselines' IRT training and is seeded.

## 1. Environment
Python 3.11.2; numpy 2.4.6, scipy 1.16.3, scikit-learn 1.9.1, pandas 3.0.6, pyarrow 26.0.0, joblib 1.6.0, torch 2.14.1 (CPU), kmedoids 0.5.5, pygam 0.12.0, pyro-ppl 1.9.2 (the last four are imported by the `benchpred` baselines). Run every script with `python3 -I` from the repository root. Reference machine: Intel Xeon Gold 6230 @ 2.1 GHz, shared host; each job used 2 threads (`OMP_NUM_THREADS=2`) and ≤ 12 GB.

## 2. Data (not in the code archive)
```
bash code/scripts/00_fetch_data.sh /path/to/bp          # clones socialfoundations/benchmark-prediction, checks out 55faff496947789f94e6b5908c77cbc3e84f81ad,
export BP_DATA=/path/to/bp/data BP_PKG=/path/to/bp      #   and verifies results/audit/data_checksums.sha256 (13 score matrices + model lists)
```
Licence of data and `benchpred` code: MIT (Copyright Guanhua Zhang, Moritz Hardt). No other data are used; the score matrices contain per-item 0/1 outcomes only.

## 3. Pipeline (script → output)
| step | command | output |
|---|---|---|
| audit | `python3 -I code/scripts/00_audit.py $BP_DATA results/audit/shapes.csv` | `results/audit/shapes.csv` |
| protocol facts, near-twin diagnostic | `python3 -I code/scripts/01_protocol_facts.py results/audit` | `protocol_facts.csv`, `near_twin.csv` |
| validity (exact unbiasedness, synthetic coverage) | `python3 -I code/tests/test_validity.py results/validity/test_validity.txt` | `results/validity/test_validity.txt` |
| two-phase experiments (one cell file per benchmark, protocol, split, n) | `python3 -I code/scripts/launch.py CODEDIR CELLROOT <variant>` for `variant` in `main bp_extrap abl_ridge abl_lr abl_n1_0.25 abl_n1_0.75 abl_strat abl_dopt abl_src`; it submits `code/scripts/10_run.py BENCH PROTO OUT D ns pred n1_frac s1_arm` jobs (run one directly to run a single benchmark) | `CELLROOT/<variant>/<benchmark>/<protocol>_s<split>_n<n>.npz` |
| `benchpred` baselines (anchor points, gp-IRT, metabench) | `python3 -I code/scripts/launch.py CODEDIR CELLROOT baselines` (runs `code/scripts/15_run_benchpred.py BENCH PROTO OUT 10 ns`) | `CELLROOT/baselines/<benchmark>/bpm_<protocol>_s<split>_n<n>.npz` |
| stratified single-phase baselines | `python3 -I code/scripts/launch.py CODEDIR CELLROOT strat` (runs `code/scripts/16_run_strat.py BENCH PROTO OUT 200 ns`) | `CELLROOT/strat/<benchmark>/sp_<protocol>_s<split>_n<n>.npz` |
| export to parquet | `python3 -I code/scripts/30_export.py CELLROOT results <commit>` | `results/draws/`, `models.parquet`, `gate.parquet`, `diag_v.parquet`, `decomp.parquet`, `settings.json` |
| summaries and gate decision | `python3 -I code/scripts/40_analyze.py results results/summary` | `results/summary/*.csv`, `units.parquet` |
| arm S and the M endpoint | `launch.py ... sel`, `sel_existing`, `s3c`, `ic`, `confirm` (cells of `18_run_select.py`, `21_run_sel_existing.py`, `20_run_s3_checks.py`, `17_inner_cv.py`, and the `confirm_*` copies of `10_run.py`/`15`/`16`/`17` on the fresh splits `interp_family2`); `19_auto_picks.py BENCH PROTO OUT.csv` → `autopicks/*.csv` | `CELLROOT/{sel,sel_existing,s3c,ic,confirm_main,confirm_baselines,confirm_strat,confirm_ic}` |
| best existing baseline per cell (source-only inner CV) | `python3 -I code/scripts/43_best_baseline.py CELLROOT/ic CELLROOT/confirm_ic results` | `best_baseline.parquet`, `best_baseline_all.parquet` |
| claim M, error decomposition, S3 vs control, autopick summary | `cp results/{best_baseline,models}.parquet results/summary/`; `44_m_endpoint.py results/summary results/summary`; `41_error_decomp.py results results/summary`; `42_s3_analysis.py CELLROOT/s3c results/summary`; `45_autopicks_summary.py autopicks results/autopicks` | `results/summary/{m_*,error_decomp*,s3_*}.csv`, `results/autopicks/*.csv` |
| arm R (selector over estimators, Addendum A4) | `launch.py ... ir` (inner CV of the candidates, `22_inner_cv_estimators.py`; family2 runs of `sel_s1`/`se_anchor` into `confirm_sel`, `confirm_sel_existing`); then `python3 -I code/scripts/46_selector.py UNITS.parquet... -- best_baseline_all.parquet CELLROOT/ir -- results/arm_r` | `CELLROOT/{ir,confirm_sel,confirm_sel_existing}`, `results/arm_r/*.csv` |
| best of all existing methods and tuned `reg_random` (Addendum A5) | `launch.py ... reg` (`23_reg_estimators.py outer|inner`); `python3 -I code/scripts/50_reference_all.py results/summary/units.parquet results/best_baseline_all.parquet CELLROOT/reg_inner CELLROOT/reg_outer results/summary` | `CELLROOT/{reg_outer,reg_inner}`, `results/summary/{reference_all_*,reg_tuned_*}.csv` |
| arm R selector against `best_existing_all` (Addendum A6; re-aggregation of stored cells, no new runs) | `python3 -I code/scripts/52_selector_vs_reference.py results/summary/units.parquet results/best_baseline_all.parquet CELLROOT/ir CELLROOT/reg_inner results/arm_r` | `results/arm_r/selector_vs_reference_*.csv` |
| why the cross-fitted AIPW Wald interval under-covers on `openllm_math` | `python3 -I code/scripts/51_openllm_math_cause.py results/draws results/summary/openllm_math_coverage.csv` | `results/summary/openllm_math_coverage.csv` |
| pooled headline of every method and ablation arm; ranking; selection diagnostics | `47_headline_all.py results/summary results/summary`; `48_ranking.py CELLROOT results/draws results/best_baseline.parquet OUT [BENCH...]` then `48_ranking.py combine OUT`; `49_selection_diagnostics.py UNITS.parquet CELLROOT/s3c CELLROOT/sel_existing OUT` (needs `BP_DATA`, `BP_PKG`) | `results/summary/{headline_all*,rank_*,s3_*,selected_items_*}.csv` |

`launch.py` calls `ht-resource run local-compute` (the world's job runner); without it, run the printed `10_run.py` / `15_run_benchpred.py` command lines directly (each `launch.py` job is a `bash -c` of such lines).

## 4. Settings and seeds
* n grid {25, 50, 100, 200} (ablations {50, 100}); n is the number of items run on the test model. Two-phase: pilot items n1 = round(n/2) (`n1_frac` 0.5; ablations 0.25, 0.75) drawn uniformly, then n − n1 second-phase items by systematic PPS sampling with inclusion probability proportional to sqrt(v) and floor alpha ∈ {0.2, 0.5}.
* Draws: `topk`, `bp_extrap`: 200 draws × 1 split; `family`, `random`: 50 draws × 4 splits; ablations 100 and 25 × 4. Cell seed = 10000·(split+1)+n; draw d uses `default_rng([seed, d])`, the bootstrap intervals `default_rng([seed, d, 1])`, the cross-fitting folds `default_rng([seed, 999])`. Family splits: seeds 7000–7003; random 25% splits: 8000–8003.
* Baselines: 10 seeds (`seed = 1000·split + s`), metabench deterministic. The IRT training of `irt_anchor` and `metabench` is replaced by a MAP fit in torch (the published pyro SVI with 2000 epochs and the 2N-parameter L-BFGS are infeasible on CPU for N up to 12k items); item selection, ability estimation, blending and GAM are the published code. One published line in `metabench.estimate_abilities` assigns a length-1 array to a scalar and fails under numpy ≥ 2.4; `15_run_benchpred.py` replaces it with the same call using `res.x[0]`.
* Intervals: nominal 90%; Wald (Hajek, finite-population corrected), rescaled bootstrap (B = 200), empirical Bernstein.
* Resampling unit of all uncertainty statements: the test model (B = 1000 in `40_analyze.py`).

## 5. Which result file feeds which exhibit (`figtab/` in the repository reads these)
`gate.parquet` → gate figure; `draws/` → accuracy-versus-n figure and main table, interval figure (coverage/width), ranking figure; `diag_v.parquet` → v-diagnostic figure; ablation rows of `draws/` and `decomp.parquet` → ablation table. Column documentation: `results/README.md`.

## 6. Run time
Measured on the reference machine (shared, load average 70–90 on 40 threads, so wall-clock numbers are upper bounds on an idle host): `results/compute.md` gives the total (101.2 CPU-hours) and the wall-clock window of each group; the final export plus analysis takes about 25 minutes on 4 CPUs.

## 7. The code-and-data archive (anonymised ZIP, ≤ 100 MB)
`python3 -I code/scripts/make_zip.py OUT.zip` builds it from a checkout whose Git-LFS objects are fetched (it refuses LFS pointers) and then checks it. Measured on the delivered tree: 97 files, 56.5 MB (limit 100 MB).

* **In the ZIP:** `code/` (library, scripts, tests; no caches), `REPRODUCE.md`, `results/README.md`, `results/protocol_frozen.md` (the plan and its addenda), `results/compute.md`, `results/settings.json`, `results/audit/` (shapes, protocol facts, data checksums), `results/validity/`, `results/autopicks/`, `results/arm_r/`, the small tables `results/{best_baseline,best_baseline_all,models,gate,diag_v,decomp}.parquet`, and `results/summary/` including `units.parquet` (one row per test model, cell and method: the input of `43`–`47`, `50`, and of the ranking and diagnostics exhibits except where they read `draws/`).
* **Not in the ZIP:** `results/draws/` (per-draw estimates, 1.3 GB), the score matrices (public data, fetched by `00_fetch_data.sh` at the pinned commit with checksums in `results/audit/data_checksums.sha256`), and the per-cell `.npz` files of `CELLROOT`.
* **Regenerating what is excluded:** the draws and every table that reads them are rebuilt by §3 from the data: `launch.py` for each variant, then `30_export.py` (about 25 min on 4 CPUs, 14 GB) and `40_analyze.py`. The runs cost 101 CPU-hours in total (`results/compute.md`; the wall clock of the reference runs was about 7 h on a shared 40-thread host, and, by division of the CPU-hours, about 25 h on a single 4-CPU machine: an estimate, not a measurement). Without rerunning the cells, `results/summary/units.parquet` in the ZIP gives the test-model-level errors of every method from which the headline tables (`47_headline_all.py`), the best-baseline selection (`43`), the arm-R selector (`46`) and the reference rows (`50`) are recomputed in minutes (`python3 -I code/scripts/47_headline_all.py results/summary OUT`).
* **Anonymity:** the ZIP contains no author or institution name, host name, absolute path, e-mail address or remote URL of the study; `make_zip.py` scans every text file for such strings and fails the build if it finds one.
