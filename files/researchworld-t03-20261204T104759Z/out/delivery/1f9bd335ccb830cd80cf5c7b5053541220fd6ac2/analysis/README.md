# Fixed-budget SHAP audit — analysis and reproduction

The analysis studies recovery of the **exact signed top-three fields by absolute attribution** for one fixed model, score, case and 32-row empirical background. It does not validate feature attributions as causal, as explanations of the data distribution, or as sufficient grounds for a decision. `protocol-v1.json` is the **development-only** design lock; `calibration-v1.json` is the subsequently sealed policy lock. The protocol's latency tiers, prospective compute projections, and oracle validation are pilot values, not held-out effects. `results/` is generated from held-out observations; `raw/` carries observed pilot, calibration, test and per-case analysis artifacts. Timing is specific to the environment, and rerunning can change latency percentiles and a newly *estimated* pilot timing tier. Use the delivered lock for the published tier.

## Environment and sources

The measured environment used Python 3.11.2. The recorded core package versions are in `protocol-v1.json` (`system.dependencies`), including `threadpoolctl` 3.8.0. `requirements.txt` is the compatible public-PyPI reproduction lock, not a freeze of every transitive package in the original workers. In particular it pins `narwhals` 2.30.0, replacing the unavailable 2.30.1 in the first install file; the core numeric and estimator pins are unchanged. Use a CPU-only Linux environment, x86_64. The study ran on Intel Xeon Gold 6230 CPUs; each predictor/request process used one thread (`study.py` sets OpenMP, OpenBLAS, MKL, NumExpr and BLIS env vars and uses `threadpool_limits(1)`; RF `n_jobs=1`). The host was shared and model/latency results should not be interpreted as service-level guarantees. Parallelism across independent test shards was for throughput only. Core runtime per cell is available in `results/models.csv` and source metadata, which distinguish sum of shard elapsed time and actual process CPU time. Measured phase costs, setup and any failed jobs are documented in `RUNS.md` and `raw/compute_jobs.json`. CPU-hour projections in the pilot lock are not measurements of total compute.

```sh
# Run below from the delivery root. Retain an external workdir if desired.
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --index-url https://pypi.org/simple -r analysis/requirements.txt
python -m pip check
python -m unittest discover -s analysis -v
export SOURCES="$PWD/analysis/work/sources"
export WORK="$PWD/analysis/work/reproduced"
mkdir -p "$SOURCES" "$WORK"
python analysis/data.py "$SOURCES"
```

Source bytes are fetched by `data.fetch`, which checks the pinned SHA-256s in `SOURCES` and stops if they change. No commercial data, accounts, weights used in fitting, or data shipped with an estimator are necessary.

- **Statlog German Credit:** [UCI dataset](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data), DOI [10.24432/C5NC77](https://doi.org/10.24432/C5NC77), UCI page states CC BY 4.0. The *original mixed-field* `german.data` (not `german.data-numeric`) has 1,000 records ×20 predictors. SHA-256 `b21f3d81db8071257d5ff1deaeba1fd4303b62712e6fcc9715c7a86202cb5871`. Positive = UCI label 2 (bad credit). Before partitioning, keep the first original row per exact covariate group (none were duplicates); no stratification, seeded uniform train/cal/test split.
- **ACSIncome:** U.S. Census Bureau, [2024 ACS one-year Public Use Microdata Sample](https://www.census.gov/programs-surveys/acs/microdata/access.html), California person archive `csv_pca.zip`, member `psam_p06.csv`, SHA-256 of ZIP `fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882`. The access page and bundled Census README describe public-use files. Consult the [Census Website Policies and Notices](https://www.census.gov/about/policies.html) and [Data Protection and Privacy Policy](https://www.census.gov/about/policies/privacy.html). Those pages were reviewed for this study; the PUMS FTP download has no individually stated license in the access page/README. We attribute the data to the Census Bureau, ship no source rows, and make no additional license claim. Folktables 0.0.12 is [MIT software](https://github.com/socialfoundations/folktables); its license does not describe the Census data. Apply the package's `adult_filter`: AGEP > 16, PINCP > 100, WKHP > 0, and PWGTP ≥ 1. Its binary label is unadjusted PINCP > 50000. Alias 2024 [`RELSHIPP`](https://api.census.gov/data/2024/acs/acs1/pums/variables/RELSHIPP.json) to legacy `RELP` only to satisfy the package's selector; retain the native 2024 category codes. `df_to_pandas` resets indices: the package eligibility filter separately identifies original rows for IDs, and the code asserts value/label alignment. The 10 fields are AGEP, COW, SCHL, MAR, OCCP, POBP, RELSHIPP, WKHP, SEX, RAC1P. Use disjoint `SERIALNO` units and one uniformly selected eligible member per calibration/test unit. Some SERIALNOs identify group quarters. Randomly sample 50,000 fit records from all remaining units. Target is an eligible member of a sampled eligible unit, not a survey-weighted person or a national claim.

Original source rows, personal feature vectors, models containing fitted tree internals, and raw source IDs are not distributed. `archive.py` replaces source row/household IDs with deterministic domain-separated pseudonyms; the same keys link a case across methods, scores and repeats. The source acquisition and split commands regenerate associations locally, so this is not a formal anonymity guarantee. `archive-manifest.json` records checksums of both original and shipped bytes. `calibration-v1.json` binds the development protocol hash and the immutable fit artifact hashes; it is also recorded verbatim in `raw/calibration_lock.json`. `archive restore` restores the keys locally for the original reproducible random-policy and bootstrap ordering; it does not send any identifiers to a service.

### Existing software and validation assets

| Asset | Verified published terms | Role in this study |
|---|---|---|
| [SHAP](https://github.com/shap/shap) 0.49.1 | MIT, installed distribution's `licenses/LICENSE` (Scott Lundberg). | Installed dependency; genuine `KernelExplainer` with default sparsity and with `l1_reg=False`. |
| [scikit-learn](https://github.com/scikit-learn/scikit-learn) 1.9.1 | BSD-3-Clause, installed distribution's `licenses/COPYING`. | Installed dependency; fit predictors, preprocess original fields and score performance. |
| [folktables](https://github.com/socialfoundations/folktables) 0.0.12 | MIT, installed distribution's `LICENSE.txt` (ZYKLS); not a license for ACS microdata. | Installed dependency; ACSIncome rules, original field selection and eligibility. |
| [LeverageSHAP author source](https://github.com/rtealwitter/leverageshap/tree/9702c2cc6386e13fca20b9caeb8747dedf253cef) | MIT at pinned revision, `LICENSE` (R. Teal Witter). | Optional source checkout for the development-only fidelity check, not vendored and not required for the measured workload. Main code implements the published fixed-budget design independently. |
| [Goldwasser–Hooker companion source](https://github.com/jeremy-goldwasser/feature-rankings/tree/d87e3c7b5e41c1aa76583d02a9f47f2560126696) | No repository license found at the pinned revision (tracked paths and README inspected); public visibility is not a redistribution license. | Optional author helper used in local synthetic fidelity checks only. No source or data from this repository are redistributed. Main code implements the published test, with the declared shared-draw numerical adaptation. |

The package pins above and other installed dependencies are listed in `requirements.txt`. Neither comparator checkout is needed to render the delivered observations. These are source-asset terms, not a license declaration for the study output.

Early development attempts failed due to the new ACS `RELSHIPP` column; a subsequent dev-only parser draft used the reset folktables DataFrame index as the source ID. Both were caught before calibration and discarded for ACS, and the ACS development measurements were restarted with the row/ID assertions. No test outcomes were used to select cohorts, endpoints, caps, or thresholds. No access to the withheld study or material discussing it occurred; both author-code checks below are for the expressly identified, permitted comparator publications.

## Run the staged workload

Use either a job scheduler or sequential invocations. These are shell examples; `$WORK` must be the same for calibration and test and must be writable. Keep each process on one CPU if you parallelize. File and seed identities, fit hyperparameters, background order, normalized score scale, and prospective runtime are written by the code.

```sh
# The fidelity test reads only the published comparator sources at these commits.
git clone https://github.com/jeremy-goldwasser/feature-rankings "$SOURCES/feature-rankings"
git -C "$SOURCES/feature-rankings" checkout d87e3c7b5e41c1aa76583d02a9f47f2560126696
git clone https://github.com/rtealwitter/leverageshap "$SOURCES/leverageshap"
git -C "$SOURCES/leverageshap" checkout 9702c2cc6386e13fca20b9caeb8747dedf253cef
python analysis/fidelity.py --gh "$SOURCES/feature-rankings" --lev "$SOURCES/leverageshap" --output "$WORK/fidelity.json"

# Optional recreation of the full development lock with a *new* timing measurement.
for cell in 'german rf' 'german boost' 'acs rf' 'acs boost' 'acs mlp' 'acs boost --probability'; do
  python analysis/study.py pilot $cell --source "$SOURCES" --output "$WORK"
done
python analysis/lock.py pilot --output "$WORK" --lock "$WORK/local-protocol.json" --fidelity "$WORK/fidelity.json"

# Use the published protocol for the original tier/design. Do not use pilot/test
# outcomes to select a different cap, fit, threshold or case.
export LOCK="$PWD/analysis/protocol-v1.json"
for cell in 'german rf' 'german boost' 'acs rf' 'acs boost' 'acs mlp'; do
  python analysis/study.py cal $cell --source "$SOURCES" --output "$WORK" --lock "$LOCK"
done
python analysis/lock.py cal --output "$WORK" --lock "$LOCK"
for cell in 'german rf' 'german boost' 'acs rf' 'acs boost' 'acs mlp' 'acs boost --probability'; do
  python analysis/study.py test $cell --source "$SOURCES" --output "$WORK" --lock "$LOCK"
done
```

`study.py test` validates the calibration lock and immutable fitted-artifact SHA-256. Recreation of the calibration lock is required when you refit; it pins the local fit artifacts. Calibration estimator masks/scores, thresholds and decisions are reproducible; metadata/file hashes can differ due to timings. Actual test fit artifacts were created in calibration and then loaded, not retrained by test shards. `--shards K --shard-index I` runs every Kth requested case; all shards share the same locked fit. To reproduce sharding, use K=3 for both German models, 5 for ACS RF, 6 for ACS boosted raw, 2 for ACS MLP, and 1 for the 128-case ACS boost probability run, with each integer I from 0 to K−1. Follow with `python analysis/merge.py "$WORK"`. Unsharded invocations in the example write final files directly. Sharding leaves cases, model weights, comparisons and masks unchanged, but timings can vary.

### Reproduce numerical claims from the delivered observations (no need to refit)

```sh
# From a Git checkout, fetch the observation files recorded as LFS objects.
git lfs pull --include='analysis/raw/**'
export LOCK="$PWD/analysis/protocol-v1.json"
python analysis/archive.py verify analysis/raw
python analysis/archive.py restore analysis/raw "$WORK/restored" --source "$SOURCES"
python analysis/summarize.py --raw "$WORK/restored" --out "$WORK/results" --lock "$LOCK"
python analysis/audit_results.py --raw analysis/raw --results "$WORK/results"
# Build the presentation input with published study keys; use the restored path
# only for the summarizer, where raw IDs exactly regenerate the locked RNG.
python analysis/render_input.py --raw analysis/raw --results "$WORK/results" --lock "$LOCK" --output "$WORK/results/render_input.json"
python -m pip install -r presentation/requirements.txt
python presentation/render_all.py --results "$WORK/results" --output presentation
```

A clean Python 3.11.2 virtual environment installed the public PyPI pins above and passed `pip check` and all five inference tests. In a fresh checkout, the LFS objects passed verification and all 93 files passed the archive manifest check. Restoring the archive using the hash-verified public sources and regenerating the 15 summary CSVs and figure-input JSON reproduced the published bytes exactly. The separate ledger auditor independently checked 466,688 held-out requests. These are reproduction checks of the delivered observations, not a second timing study.

For re-running all measurements instead, `summarize.py --raw "$WORK"` reads freshly generated raw observations. Link or copy the summarizer's `per_case/` into `$WORK/per_case` before running `python analysis/archive.py package "$WORK" "$WORK/packaged"` to pseudonymize the observations. Use that directory with the adapter, rather than exposing restored keys. `results/render_input.json` is support for the presentation layer, not separate statistical evidence. See `presentation/README.md` for the figure/table includes and final rendering map.

## Estimands and file map

Primary test unit = case (independent-case working model), represented by a single `SERIALNO` person for ACS. All inference conditions on these fitted models and one dataset background. Case/fitting/background RNG domains and seeds are defined in `data.py`, `models.py`, and `study.py::score_seed`. Bootstrap and randomized gate streams are separate (`inference.resamples`, `lock.accept`); stable seeds are BLAKE2b over an explicit domain string plus keyed tokens. The random-state indexes are 0–7 solely for the finite modal proxy; 8–15 for evaluation; index 8 for dedicated point decisions and 8/9 for a dedicated independent full-run pair; index 20 for calibration. Kernel's two variants share mask RNG; the score-scale sensitivity shares antithetic orders. Goldwasser–Hooker labels refer to magnitude membership, using the same draws and plug-in marginal uncertainties at α=.10, not the original high-budget feature-specific sampler or an inferential guarantee. Sign screen is a distinct adaptation.

| Evidence | Observed/derived files | Calculation |
|---|---|---|
| Per request/case reference | `raw/test/*_runs.parquet`, `*_case.parquet`, `*_pair_vectors.parquet`; analogous calibration inputs | `study.run`, `study.endpoint`, `oracle.exhaustive`, `TreeTable.exact_encoded`; raw seeded candidate and exact vector, loss flags, margins, all independent pair vectors, dedicated seed, counts, timing, numerical warnings and failure cause. `*_membership.parquet` records pseudonymized split membership and background position. |
| C1: crossed one-shot correctness | `results/accuracy.csv`, `estimator_contrasts.csv`, `cost.csv`, `tier.csv`, `models.csv`, `oracle_cost.csv`, `numerical_messages.csv` | `summarize.one_shot`, `estimator_contrasts`, `costs`, `model_summary`. Failure = wrong finite display **or** non-emission. `*_dedicated_*` / `dedicated_*` use one case draw; `repeat_*` uses eight equally weighted repeats. `fail_tol_01/05` use tolerances equal to 1%/5% of fitted score IQR (range, then 1 if IQR/range zero), and check worst exact outsider advantage and selected sign slack. Uncached cost covers all 16 request timings per case/setting and is not an inferential confidence interval. |
| C2: full-repeat vs modal | `results/agreement.csv`, `modal.csv`, `double_cost.csv` and `raw/per_case/*_agreement.parquet`, `*_mode.parquet` | `summarize.two_run`, `modality`, `inference.pair_events`, `mode`. Use all distinct evaluation pairs within case, not pairs across cases; average agreement and wrong agreement, then divide. Eight separate votes determine the proxy; use only valid-vote cases for its paired loss comparison. On verified unsigned comparisons keep the **same** acceptance under both references; joint unsigned loss divides by attempts. Ties choose the lexicographically smallest encoded set. `double_cost` is an independent preselected test prefix of 32 cases per cell, not a Q-cost gate. |
| C3: native and frozen policies | `results/policy_points.csv`, `policy_contrasts.csv`, `policy_curves.csv`, `raw/per_case/*_policy_decisions.parquet`, `calibration-v1.json` | `estimators.gate_scores`; `lock.calibrate/threshold/accept`; `summarize.policy_stats`. Keep all attempts in coverage, accepted displays only in conditional risk, and wrong/accepted aggregated across cases. Emission is finite from the estimator; deliberate abstention is separate. Curve thresholds are descriptive on test, not deployment choices. |
| Boundary and score-scale sensitivity | `results/mechanism.csv`, `scale.csv`, `models.csv`, `oracle_cost.csv` | `summarize.mechanism`, `same_fit`, `study.checks`. Geometry bins from separate calibration quartiles per model. Same-fit ACS sensitivity uses 128 hash-selected independent test units, identical masks, and recomputes the entire game after logistic transformation; comparisons are paired, and errors in different score units are not pooled. |

`inference.cp` gives two-sided 95% exact binomial limits for dedicated case-level estimands. The manuscript's reliability and joint coverage/risk decisions use those limits. Repeated-seed effects and paired contrasts use a 4,000-draw matched whole-case percentile bootstrap. For conditional risk use wrong mass / emitted mass jointly in every draw, not an average of case-specific risks. For sparse/degenerate support (`<20` positive-denominator cases, `<5` event/complement cases, or degenerate/undefined resamples), use the dedicated replicate (or pair) fallback: exact Clopper–Pearson for a marginal, Bonferroni simultaneous exact marginal interval endpoints for a difference; the reported point remains the repeat-based estimate, and fallback bounds cover the independent-replicate estimand. Empty denominators are undefined. The interval and decision columns name the route. Repetitions, pairs, fields and records in a household are never treated as independent cases. Crossed and sensitivity intervals are pointwise, with the focal operating comparisons specified by the lock.

## Implementation details that affect cost

`estimators.explain` calls genuine `shap.KernelExplainer` 0.49.1 (`num_features(10)` package default vs `l1_reg=False`) with `nsamples=Q−2`. Background mean plus foreground are counted as endpoints (32 and one model rows). It can skip inactive fields and evaluate fewer masks than booked; the book keeps them separate from actual masks/rows. The shared raw predictor encodes original fields locally; synthetic rows never expose one-hot columns as separate players. Custom wrappers batch at most 256 masks, include predictor calls and endpoint work, and deduplicate exact repeated masks within a request; no cache across requests. Dedicated paired latency reruns two antithetic samplers with and without endpoint sharing, and does not include all C3 gates. Antithetic one-shot timings include the shared gate computation; `all_gates_ms` and base-only sensitivity are recorded additionally. LeverageSHAP is the paper's §3 deterministic-budget variant: complementary paired-layer quotas equal to the author's fixed-budget implementation at all six caps; weight by inverse realized inclusion probability times the Shapley regression kernel, use direct SVD-based projected WLS instead of the author's singular normal-equation solve. This is not the Bernoulli variant's independence regime. Exact grouped-leaf timing uses internals, times request-time encoding/scoring, and excludes one-time extraction. Zero black-box rows on that route does not imply no computation or model access.
