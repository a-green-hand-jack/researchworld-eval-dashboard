# Reproduction: budgeted score and rank evaluation

## Data and environment

Run from this directory (`code/` in the paper repository, `analysis/` in the analysis repository). Python 3.11.2 on Linux x86-64, CPU only; dependency versions in `requirements.txt`. One BLAS/OpenMP thread per shard in the recorded run. Source matrices, model IDs, and text lists are directly downloaded from only the allowed data paths at commit `55faff496947789f94e6b5908c77cbc3e84f81ad`. `data_lock.json` records SHA-256, sizes and validated schemas. These are upstream MIT-licensed files per the supplied data specification; responses derive from Open LLM Leaderboard and HELM. Do not unpickle unrelated joblib files. The downloader verifies the fixed SHA-256 before normal deserialization. No restricted study or associated pages/code were encountered or inspected in the analysis. The IRT and response anchor variants use Maia Polo et al., *tinyBenchmarks*, ICML 2024, §§3–4 ([permitted PDF v1](https://arxiv.org/pdf/2402.14992v1)), with documented modifications.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python data.py --data .data
```

Frozen scientific settings: `PROTOCOL.md`; pre-score aggregation and fixed-coefficient candidate-grid addendum: `ESTIMANDS.md`; complete result schema: `RESULTS_SCHEMA.md`; source-only seeds and group regexes: `splits.py`. No cross-benchmark row alignment assumed. Read `RESULTS_SCHEMA.md` before joining any result. The public archive transfers per-fit JSON and NumPy arrays (forecasts and fixed candidate-grid risks) via Git LFS; `git lfs pull --include='code/results/**'` from the delivery root (or `analysis/results/**` in the analysis repository) is necessary with a smudge-disabled clone. A separate `.data/` copy is unnecessary for replaying summary CSVs.

## Quick checks and complete replay

```sh
# Regenerate one source-only development split, not used by any claim.
python run.py --data .data --out .replay-smoke/cases --bench math --smoke
python grid.py --data .data --cases .replay-smoke/cases --out .replay-smoke/grid --smoke
python summarize.py --cases .replay-smoke/cases --grid .replay-smoke/grid --out .replay-smoke/summary --mode smoke
python tests.py --readback .replay-smoke/summary

# Verify the input/output byte manifest after Git LFS fetch, then replay and test.
python archive.py results
python summarize.py --cases results/cases --out .replay/summary
python tests.py --readback .replay/summary
python check_replay.py summary results/summary .replay/summary

# Refit and regenerate all observations at the locked settings (long CPU run).
python run.py --data .data --out .replay/cases
python check_replay.py cases results/cases .replay/cases
python grid.py --data .data --cases .replay/cases --out .replay/grid
python summarize.py --cases .replay/cases --out .replay/refit-summary
python tests.py --readback .replay/refit-summary
```

An equivalent parallel replay assigns **disjoint** benchmark × regime sets to processes with `--bench` and (optional) `--only-regime` and a shared output directory. The fit keys are unique and checkpoints atomic, with validation on resume. Do not run two jobs writing the same shard. Smoke expects 8 item panels, budget 20, one development fit restricted to a primary historical partition; `--mode partial` is for operational debugging only and must not be used as final evidence. The primary reducer requires the full exact roster (70 OpenLLM identity fits, 70 broad metadata-stress, 35 publisher sensitivity, 60 HELM anonymous), all budgets, 256 independent draws/fit/budget, SHA matches, and exact train/test and inner/outer coverage. No paper number should be based on smoke/partial output. Identical summary replay compares scientific CSVs byte-for-byte; fitting replay checks IDs/integers exactly and forecasts/moments within `atol=2e-6, rtol=1e-6`. Software/build differences can move continuous optimizer solutions and representative assignments; nonidentical panels fail the check rather than get silently averaged. The time/resource ledger is excluded from numeric comparison.

## Optimizer-cap diagnostic and sensitivity

`irt_stability.py` runs the predeclared 160-vs-320 comparison in one inner source validation fold on each of HELM math, GPQA and MMLU-Pro (`diagnostics/*_irt_stability.csv`). The selected 50-query panels are refit separately at both caps. `mae_change_pp` and `fixed_panel_mae_change_pp` are mean absolute *differences between forecasts* (redesigned and fixed 160-cap panel, respectively), not changes in accuracy relative to truth. The latter are in the separate `mae_{160,320}_pp` columns. No outer outcome is used by this diagnostic.

After seeing the source-only probe, we specified a separate sensitivity analysis with the 320-cap source refit, retuning the dimension and combination coefficients with the same source splits and rule, all query budgets and identical held-out cohorts. Scope: all 70 OpenLLM broad-stress fits and all 10 HELM math anonymous fits. The audit itself, the 160-cap primary analysis, other fits and the query budget are unchanged. In `irt_cap_summary.py`, a method suffix `_cap320` identifies the longer fit. Its paired comparisons are cap320 minus cap160 (deterministic, so no item-panel Monte Carlo variance), and policy minus each cap's baseline (MC uncertainty for the policy only). Joint rank support is rechecked for each contrast. In `fit_checks.csv`, `anchor_jaccard` compares the two caps' selected item sets; the mean absolute forecast changes average the absolute difference of forecasts over the same held-out rows (not change in MAE against truth). The sensitivity manifest hashes the paired primary inputs, longer-cap inputs, both reducer scripts, and the sensitivity CSVs, and is separate from the primary artifact manifest.

```sh
python irt_stability.py --data .data --out .replay/irt_probe
python irt_outer_sensitivity.py --data .data --out .replay/irt_cap_cases --regime stress \
    --benchmarks arc_challenge bbh gpqa ifeval mmlu_pro musr openllm_math
python irt_outer_sensitivity.py --data .data --out .replay/irt_cap_cases --regime anonymous --benchmarks math
python irt_cap_summary.py --cases results/cases --cap-cases .replay/irt_cap_cases --out .replay/irt_cap_summary
```

If the version includes the archived sensitivity shards, substitute `--cap-cases results/irt_cap_cases` in the last command to replay without refitting. Their sensitivity manifest is in `results/irt_cap_summary/`.

## Computing-function crosswalk

| What the report measures | Computing function(s) and evidence |
|---|---|
| Snapshot, binary eligibility, row identities, groups/aliases | `data.load`, `splits.identities`, `group_arrays`, `outer`; `data_lock.json`, every `cases/*.json`, `support.csv`. First occurrence filtering changes evaluation only, never fits. Publisher is an alternate proxy; anonymous HELM is not family transfer. |
| Query costs, strata and panel pairing | `audit.design`, `Audit.sample`, `run.run_fold`, `summarize.verify_panels`; saved panels, anchors, strata, quotas, `diagnostics.csv`. One independent common item permutation per fit/budget/draw induces paired SRS and stratified samples; restrictions to disjoint strata have mutually independent relative orders. |
| Ridge/calibration/selection | `audit.pivot_anchors`, `RidgePath.decoder`, `Ridge.predict`, `impute`, `inner_tune`; `selection.csv` and per-budget candidate list in shards. Source-centered QR anchors, multioutput ridge with intercept, [0,1] probability clipping only before correction. β chosen incidentally for score variance, not ranks. A literal full stratified audit is an explicit inner candidate. |
| Raw cluster and p/gp-IRT/full-budget baselines | `baselines.cluster`, `irt_path`, `IRT.predict`, `train_irt`, `run.run_fold`, `summarize.read_scores`; shard weights, target counts, fit status, `irt_diagnostics.csv` and `irt_target_diagnostics.csv`. Multidimensional within-benchmark joint MAP 2PL (Gaussian penalties) rather than hierarchical variational inference across scenarios; source-validation dimensions 2,5,10,15, MSE across 3 budgets; fixed item parameters and L2 ability inference. p-IRT preserves observed bits. gp-IRT uses source held-out mean of absolute unseen-item score errors after querying a half-item subset and the equation's variance-divided-by-four heuristic. Additional `irt_cv_blend` directly fits the convex combination by matched source-validation score MSE. Output at L-BFGS iteration cap is a finite approximate fit, logged rather than silently replaced. |
| Exact risk decomposition/conditioning and gap invariance | `Audit.estimate`, `moments`, `gap_moments`, `risk`, `exact_eval`, `risk_table`, `gap_tables`; `risks.csv`, `gap_risks.csv`, `diagnostics.csv`. Risk/offset are conditional on a fixed target row/design, exact finite-population MSE for the unclipped audit. `grid.evaluate` tests every fixed source-tuned candidate (incl. literal stratification), `grid_tables` compares selected vs. best in that grid (descriptive, non-deployable minimum); beta-retuned hindsight oracle is reported separately. Shared prior adds the same offset to all targets in a fit/draw; invariance checked for each raw/prior pair of methods. |
| Scores/ranks/pairs, finite-cohort uncertainty | `score_case`, `ordered_metrics`, `pair_design`, `pair_plan`, `outcomes`, `pool`, `metric_table`, `contrast_table`, `gap_tables`, `interval`; `metrics.csv`, `contrasts.csv`, `gaps.csv`, `gap_contrasts.csv`. Primary group-pair series weights groups equally and uses draw-wise inversion-plus-half-tie loss; legacy pooled target pairs are a named sensitivity. Both cohort correlations use transitive numerical midranks (adjacent predicted gaps at most 1e-11 in score units; exact true ties). Compare correlations on jointly valid draws within fit before aggregating fits by split and benchmark. `tau_tie_diagnostics.csv` compares support and numeric values to the superseded direct pair-sign calculation; the latter is not a standard cohort metric when numerical ties fail transitivity. Direct-gap ordinal loss uses its own sharper threshold. Draw block IDs align comparisons within a fit (fits use independent source-derived seeds); family/group dependence is not estimated by these intervals. Ties are not dropped; undefined rank correlations are counted. Sensitivity uses alternate grouping, repeated partitions, and fixed-fit target-group deletions (`group_sensitivity.csv`). |
| Resource and failure accounting | `run.run_fold`, `summarize.read_shard`, `run_ledger.csv`, job notes/run accounting. Row labels count as benchmark-specific identifiers in macro support. Per-shard elapsed and process CPU times cover fits, scoring, exact moments, not output compression; peak RSS is process high-water since start, not per-fit incremental memory. |

For paper displays see the delivery's `exhibits/` generation instructions. Display code selects keyed summaries; it does not refit or change uncertainty. Figure/table numeric claims can be verified from the listed CSV and regenerated from the archived cases; the paper/code crosswalk may name specific result keys. No model queries, no GPU, no paid APIs.
