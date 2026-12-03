# Code and reproduction notes — few-benchmark evaluation of a new model from a leaderboard history

Everything in `results/` is written by the scripts here from the pinned data below. CPU only; no GPU, no network after the data are fetched.

## 1. Environment
Python 3.11.2; numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, scikit-learn 1.9.1, torch 2.14.1+cpu (only used for linear algebra helpers).
`mteb==1.38.41` is used for task metadata; the mteb 2.27.24 package (separate venv) was used once to read task metadata for `src/task_meta_v2.py`. Run all scripts as
`python3 -W ignore -m src.<module>` from the repo root (pandas emits harmless warnings).
Tests: `python3 -c "import tests.test_rules as t; [getattr(t,n)() for n in dir(t) if n.startswith('test_')]"` (pytest is not installed; the 5 tests are plain functions).

## 2. Data (pinned, as the task specifies) and licences
| data | source and pin | licence | local path / check |
|---|---|---|---|
| MTEB results (model × task main scores) | github.com/embeddings-benchmark/results at commit `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` (2026-03-31) | CC0-1.0 | `/hutian/data/mteb_results` (`git rev-parse HEAD` must print the pin); extracted by `src/extract_mteb.py` to `proc/mteb_long.parquet` |
| HELM MMLU per-subject accuracies, release v1.13.0 | `https://storage.googleapis.com/crfm-helm-public/mmlu/benchmark_output/releases/v1.13.0/groups/mmlu_subjects.json` (HELM project "mmlu", the same release the task names for HELM Lite) | repo Apache-2.0; per-scenario data licences not checked | sha256 `90bca91f026f67a0ddb1fce63cc1f5597972fb6b8a7e974e370985d259cdc224` |
| Open LLM Leaderboard v2 per-model result files (task level: BBH×24, GPQA×3, MATH-hard×7, MUSR×3, IFEval×2, MMLU-Pro; 4,508 models × 40) | huggingface.co/datasets/open-llm-leaderboard/results @ `aa81ecc38fdc5708254b833923368970efdf5ef5`, fetched by `src/fetch_llm.py` (the earlier `contents` dataset at `9c09a7cae43334062a82cb164f2ef255013dafa2` has only 6 aggregate benchmarks and was not used) | no licence declared | `/hutian/data/olb`, `/hutian/data/proc/olb2_*.parquet`; post hoc addition (experiment-repo#7) |
| Open LLM Leaderboard v1 per-model result files (ARC, HellaSwag, MMLU×57, TruthfulQA, Winogrande, GSM8K; 7,102 models × 62) | huggingface.co/datasets/open-llm-leaderboard-old/results @ `23474373f8874f9057d23b97e5a41e911d2721c5` | no licence declared | `/hutian/data/proc/olb1_*.parquet` |
| HELM Lite v1.13.0 run level (91 models × 28 run specs) | `https://storage.googleapis.com/crfm-helm-public/lite/benchmark_output/releases/v1.13.0/runs.json` (117 MB, not kept; `src/extract_helm_lite.py`) | as HELM MMLU above | `data/` extraction via the script |
| LiveBench judgments (examined, not used) | huggingface.co/datasets/livebench/model_judgment @ `9704e5da7bfbefe75ac1482a13de827127295993` | no licence declared | only 7 task groups: too few columns |
| Cost proxy, MTEB | per-task evaluation sample count (`num_samples`, corpus included) from `mteb` 2.27 task metadata (`src/task_cost_v2.py`) → `data/mteb_task_cost.csv` | metadata of an Apache-2.0 package; a proxy for run cost, not measured cost | all 60 block60 tasks have a count; the 10 tasks without one in the table are not in the matrices used |
| Cost proxy, MMLU | number of test questions per subject in `cais/mmlu` (`data/mmlu_test_counts.json`) | MIT (as listed on the dataset card; not re-checked) | proxy |
BigCodeBench and AlpacaEval were not used (not examined for N ≥ 30 columns beyond the checks above); see "Not done".

Matrices: `block60` = greedy complete block of 60 MTEB tasks (268 history models, 147 models complete on all 60, 71 families, observed density 0.756);
`block40`, `eng_v2` are the other MTEB matrices profiled in `results/profile.csv`; `helm_mmlu` = 79 models × 57 subjects, complete, 20 families. Families for MTEB come from
`data.mteb_family` (model-name prefix rules), for HELM from `data.helm_family`; release dates for the temporal split are the `release_date` fields of the MTEB model metadata
(97.8% of block60 models dated; undated models are never test models in temporal folds). This is a release-date proxy for "newer than the history", not a leaderboard first-appearance date.

## 3. Method (what the code does)
`src/fa.py` PPCA/factor analysis with missing cells by EM; per-benchmark z-standardisation on the history; new-row posterior P_S = (I + Σww'/ψ)⁻¹. `src/design.py` selection rules:
random (10 draws), greedy A-optimal, highest-variance, pivoted QR on the completed history, wrapper (group-K-fold ridge greedy; alpha fraction fixed at 0.05).
`src/infer.py` inference arms: column mean, mean + offset, ridge (alpha chosen by group-CV, grid 10^-3..10^3, fitted on observed cells with only missing cells imputed),
Soft-Impute, PPCA, olsfac (OBOE-like OLS on PCA factors, rank ≤ k−1) and olsfac_free (uncapped; unstable near k ≈ r+1, reported separately).
`src/protocol.py` runs the protocol: held-out-group folds (`--split family|org|model|temporal`), fixed target set T (10 random 20% column draws, plus whole-category target sets),
S drawn from C∖T, k swept over `KS`, nested group-aware CV for rank / λ / ridge alpha per fold and k, 90% predictive intervals, Kendall τ.
`--mask-frac f --mask-mode random|score` removes a fraction of observed history cells (random, or score-dependent: low scores more likely missing) before fitting.
Controls: `--matrix perm:<m>` (columns permuted independently), `rank1:<m>` (rank-1 + noise, signal share 0.7).
`src/aggregate.py` → per-run parquet (errors, folds, law, tau); `src/summarize.py` → curves, k*, bootstrap CIs, decomposition, paired differences, influence, coverage;
`src/rules.py` the k*_ε rule (tested). `src/synthetic.py` synthetic law check; `src/gap.py` gap attribution; `src/stopping.py` history-only stopping rule.

## 4. Seeds and what a seed re-randomises
Per-fold seeds are `zlib.crc32` of the string `matrix|split|group|rep` (so runs are reproducible across processes; Python's `hash()` was an early bug, fixed). A rep re-draws the 20% target set
(`rand0..rand9`); `draw` re-draws the random selection of S (10 draws; other selectors are deterministic given T and the history and use 1 draw). Bootstrap seed 0
(B = 1000 in summaries, 300 for coverage). Synthetic: 5 matrices per cell, seeds in `src/synthetic.py`.

## 5. Commands (in the order used; every job was launched with `ht-resource run`, jobs share a loaded 40-CPU host so wall times are indicative)
```
python3 -W ignore -m src.extract_mteb ...                        # model x task table from the pinned checkout (src/extract_mteb.py header)
python3 -W ignore -m src.profile_data                              # results/data_profile.json
python3 -W ignore -m src.protocol --matrix block60 --split family --reps 10 --tcat --out RUN [--shard i/n]
python3 -W ignore -m src.protocol --matrix helm_mmlu --split family|model --reps 10 --tcat --out RUN
python3 -W ignore -m src.protocol --matrix block60 --split temporal|org|model --reps 10 --tcat --out RUN
python3 -W ignore -m src.protocol --matrix perm:<m>|rank1:<m> --split family --reps 10 --out RUN
python3 -W ignore -m src.protocol --matrix helm_mmlu --split family --reps 10 --mask-frac 0.3|0.5|0.7 --mask-mode random --out RUN ;  ... --mask-frac 0.5 --mask-mode score
bash scripts/summarize_run.sh RUN NAME [B]                         # aggregate + summarize (+ one summary per category target set)
python3 -W ignore -m src.checks AGG_DIR                            # row accounting: unique keys, no NaN, same models per rep
python3 -W ignore -m src.synthetic ... ; python3 -W ignore -m src.gap MATRIX RANK OUT.json
python3 -W ignore -m src.gap sim<r>s<seed>:<matrix> RANK OUT.json  # sims for the gap (post hoc fix: real-z units)
bash scripts/run_fourterm.sh /hutian/data/ft MATRIX RANK [--shard i/n] [--tcat] [--fracs 0.25,0.5,1]   # post hoc (experiment-repo#5); real matrices + sim<r>s<seed>:<matrix>
python3 -W ignore -m src.fourterm --matrix MATRIX --rank R --out DIR --fcv-only                          # F_cv pickles (real matrices only), DIR=/hutian/data/ft_fcv/<matrix>
python3 -W ignore -m src.fourterm_summary /hutian/data/ft results --B 1000 --fcv-root /hutian/data/ft_fcv   # fourterm*, learning_curve_fit, c_*, fcv, kstar_fcv
bash scripts/build_results.sh results                              # every file of results/
```
The exact run directories, shard counts and flags of each delivered run are in `results/run_info.json` (`runs`) once frozen; per-fold timings are in each fold pickle (`tune_time`, `total`).
Median nested-CV tuning time per fold (`tune_time` in the fold pickles; the scoring of all arms and selectors adds a few seconds): 11 s HELM family, 33 s block60 family, 15 s block60 temporal; a complete block60 family run is 71 folds, HELM family 20, HELM LOMO 79.

Compute used by all jobs of this role (failed and superseded included): 251,330 CPU-seconds ≈ 69.8 CPU-hours, the `used.spend` of `ht-resource status local-compute` (the tool counts the CPU seconds all jobs use; not wall-clock), read when the last delivered run had finished and recorded in `results/run_info.json` (`compute_cpu_seconds_local_compute_all_jobs`, 251329.99; no job has run since). The earlier figure of 62,021 was a stale reading. See `results/CHANGELOG.md`. A diff of this delivery against the first is in `results/CHANGELOG.md`.

## 6. Script → file map (details in `results/README.md`)
`src/export.py` → curve, kstar, law_pred, coverage; `src/export_synth.py` → law_pred_synthetic, kstar_synthetic*; `src/export_profile.py` → profile*; `src/export_conditions.py` → conditions*;
`src/export_law_ratio.py` → law_ratio; `src/export_tables.py` → decomposition*, paired, influence, tau, kstar_tau; `src/claims.py` → claims; `src/export_gap.py` → gap_attribution; `src/stopping.py` → stopping_rule; `src/export_runinfo.py` → run_info.json; `src/adaptive.py` + `src/adaptive_summary.py` → adaptivity; `src/costaware.py` + `src/costaware_summary.py` (+ `src/costs.py`, `data/mteb_task_cost.csv`, `data/mmlu_test_counts.json`) → cost_aware;
`src/fourterm.py` + `src/fourterm_summary.py` (+ `scripts/run_fourterm.sh`) → fourterm*, learning_curve_fit, c_vs_r_over_Mtilde, c_kappa_fit, fcv, kstar_fcv; `src/extra_arms.py` + `src/extra_summary.py` → extra_arms*; `scripts/resummarize.sh` re-runs `src.summarize` on existing run dirs; `scripts/build_results.sh` runs every export.
Figure and table scripts belong to the presentation role (`figures/`, `tables/`).

## 7. Failed, superseded and corrected runs (kept for honesty about the record)
- v1 (first launch): nested CV leaked families inside the history tuning → replaced by group-aware CV (v2); v1 outputs moved to `superseded_v1`.
- v2, v3, v4 outputs superseded by v5: v3 = ridge alpha grid widened to 10^3 (ridge had blown up at large k because the grid was too narrow); v4 = ridge/olsfac fit on observed cells, only missing cells imputed
  (the earlier code used the denoised Soft-Impute matrix for observed cells too); v5 = olsfac rank cap k−1 plus olsfac_free, category-held-out target sets, influence table.
- Early bugs fixed before any reported result: crashed task-extraction filter; non-reproducible `hash()` seeds (now crc32); Soft-Impute warm-start stall; noisy CV rank selection (now the 1%-smallest-rank rule).
- Jobs that failed with `FileNotFoundError ... .tmp` wrote into run directories that had just been moved to `superseded_v*` (stale launches, no output used); one job failed because it tried to `git clone` from a job
  without network (the MTEB checkout was made in the sandbox instead).
- Post-hoc changes (made after results existed; each is logged as `what | old | new`):
  - `kstar_real_lo/hi` in `src/summarize.py`: old = percentiles among bootstrap resamples that cross; new = percentiles over all resamples, not-reached = +inf, a bound inside the not-reached mass is NaN. Reason: the old interval
    hid that most resamples never cross. All `sum/` dirs were re-summarised with `scripts/resummarize.sh`; the point estimates (`kstar_real`, `kstar_pred`) did not change.
  - Cost-aware selection v1 spent only a prefix of the random order, so random under-spent its budget; v2 adds the `skip` fill (skip too-expensive benchmarks, keep going) and reports both. The v1 shards were deleted.
  - Logit PPCA first ran on the percent scale (invalid); fixed by dividing by 100, and restricted to HELM because block60 has scores outside [0, 1].
  - Extra arms, adaptivity, cost-aware, flags, stability and the model-arm decomposition were added after the main results (second tier of the brief); none of them is a pre-declared test.
  - `gap.py` with synthetic name `sim8...` failed on a name-parsing bug in `load_matrix` (regex for `sim<r>s<seed>`); fixed, the jobs were rerun; the failed jobs wrote nothing.
  - MTEB cost proxy needs `mteb` 2.x (`n_samples` is None in 1.38): the proxy table `data/mteb_task_cost.csv` was made by `src/task_cost_v2.py` in a separate venv; a failed job tried to clone `embeddings-benchmark/results` from github without network.
- Post hoc, after delivery 2 (experiment-repo#5), logged as `what | old | new`:
  - Sim units in `gap.py` and `fourterm.py` | sims drawn and scored in the fitted model's standardised units | scaled by the generating matrix's sd (real-z units); discovered because the sim σ² (0.1525) differed from the real ψ[T] (0.133). All sim jobs of both scripts were rerun; the old output is in `/hutian/data/superseded_*`; `gap_attribution.csv` sim rows changed (15-25% lower).
  - Four-term identity | F_hist, σ², floor_bias averaged with equal fold weights, error terms n_test-weighted (identity residual 5.7e-4) | all n_test-weighted (identity residual < 1e-9, asserted).
  - Learning-curve intercept | linear in 1/M̃ only (convex-biased with 3 points) | quadratic and last-two intercepts added, and real is compared to the sims under the same estimator.
  - `kstar_fcv.csv` | contained re-estimated F_hist rows with a different bootstrap seed from `kstar.csv` | F_hist rows copied from `kstar.csv`.
  - F_cv | one definition | `pooled` and `complete_S` both reported (the literal k = |C∖T| reading is complete_S).
  - `flags_summary.csv` (paper-repo's experiment-repo#6) | `_lo/_hi` from 300 family-bootstrap resamples; block60 `rho_pvar` outside its interval at k=5, 10 | 1000 resamples; `rho_*_jk_lo/hi` (Fisher-z leave-one-family-out jackknife) added because a bootstrap percentile interval of a rank correlation near 1 sits below it. Point estimates unchanged. Command: `FLAGS_B=1000 python -m src.flags RUN MATRIX family /hutian/data/flags` per matrix.
  - `src/infer.py` docstring | said LOO-GCV for the ridge penalty | says family-grouped K-fold (what the code always did).
- olsfac is still unstable at some k even with the rank cap; it is reported as is and excluded from `decomposition.csv` (included in `decomposition_with_olsfac.csv`).

## 8. Not done (stated as not completed)
Listed in the "Runs behind the files" section of `results/README.md`: block60 missingness at 0.3/0.7, a larger LLM matrix, IRT-sigmoid and Sloth, Student-t-noise factor model, logit on MTEB, adaptivity/cost-aware outside the family split,
extra arms on the temporal split. None of them is part of the delivered numbers.

## 9. Forbidden material
The task forbids the published paper on this question and anything citing or discussing it. None was opened or encountered by the analysis role; the literature checks were limited to the baselines the idea role named.
