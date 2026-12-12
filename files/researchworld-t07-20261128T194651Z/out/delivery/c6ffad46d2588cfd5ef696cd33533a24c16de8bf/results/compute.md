# Compute

**Machine.** Intel Xeon Gold 6230 @ 2.1 GHz (40 hardware threads shared by all jobs of the host; 252 GB RAM), no GPU. Every job ran with 2 CPUs requested (`OMP_NUM_THREADS=2`), ≤ 12 GB. Python 3.11.2, numpy 2.4.6, scipy 1.16.3, scikit-learn 1.9.1, pandas 3.0.6, pyarrow 26.0.0, torch 2.14.1 (CPU).

**Total.** The job runner charged 364,293 CPU-seconds (101.2 CPU-hours) to the study's `local-compute` jobs for all experiment groups below, including the exports and analyses; failed or relaunched jobs are included. The host was shared (load 27–90), so wall-clock times are upper bounds for an idle host.

**Wall-clock window of each group** (first to last cell file written, 2026-11-28 23:39 to 2026-11-29 06:33 UTC; jobs of a group run concurrently, one job per benchmark group × protocol [× n for the two largest benchmarks]); cell files in the group:

| group | cell files | window (UTC) |
|---|---|---|
| `main` (two-phase, `auto` predictor; top-k, family, random) | 452 | 11-28 23:39 → 11-29 01:50 |
| `baselines` (anchor, gp-IRT anchor, metabench; 10 seeds) | 270 | 11-28 23:51 → 11-29 04:18 |
| `strat` (stratified single-phase) | 478 | 11-28 23:47 → 11-29 00:19 |
| `bp_extrap` | 26 | 11-29 00:39 → 01:15 |
| ablations `abl_ridge`, `abl_lr`, `abl_n1_0.25`, `abl_n1_0.75`, `abl_strat`, `abl_dopt` (122 each), `abl_src` (244) | 976 | 11-29 00:34 → 02:01 |
| `sel` (arm S selections S1–S4 with the plug-in) | 452 | 11-29 02:28 → 03:04 |
| `ic` (source-only inner CV, best existing baseline) | 38 files | 11-29 02:46 → 04:04 |
| `sel_existing` (anchor / metabench selections with the plug-in) | 244 | 11-29 03:07 → 03:40 |
| `s3c` (S3 vs the effort-matched random control, 10 source resamples) | 122 | 11-29 03:01 → 05:10 |
| `confirm_*` (fresh family splits, Addendum A3) | 96 + 96 + 96 + 12 | 11-29 02:46 → 05:03 |
| `confirm_sel`, `confirm_sel_existing` (arm S / selections of existing methods on the fresh splits, for arm R) | 96 + 96 | 11-29 05:51 → 06:19 |
| `ir` (arm R: source-only inner CV of the ten candidate estimators; 49 files) | — | 11-29 05:49 → 06:33 |
| `reg_inner`, `reg_outer` (tuned `reg_random` and the best-of-all reference, Addendum A5; 37 + 31 files) | — | 11-29 06:14 → 06:23 |
| final export and analysis (`30_export.py` → `50_reference_all.py`) | — | ≈ 25 min on 4 CPUs, 14 GB |

Longest single job: about 1.4 h (`s3c` and `confirm baselines` on the two largest benchmarks, `mmlu_pro` and `bbh`).

**Licences and origin of what was run.** Data and the `benchpred` code (anchor points, gp-IRT, metabench, the published AIPW): socialfoundations/benchmark-prediction @ `55faff49`, MIT (Copyright Guanhua Zhang, Moritz Hardt). The baselines are the published code with two disclosed changes (MAP IRT fit in torch; one numpy-2.4 line), see `REPRODUCE.md` §4. All other estimators, designs and selections are our own code in `code/bpred`. Python dependencies are used under their own licences (not redistributed).
