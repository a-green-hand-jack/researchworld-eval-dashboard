# Fixed-game SHAP reliability: analysis and replication

This CPU-only audit evaluates signed top-three original-field displays relative to exact values of the same finite-background game. `PRETEST.md` records the pre-held-out protocol and development checks. `RESULT_SCHEMA.md` defines reported estimands and artifact keys. The paper delivery contains results under `analysis/results/`; locally generated private intermediate files go in `work/` and are not needed to regenerate a published plot from the summary artifacts.

## Data sources and use

- **UCI Statlog (German Credit Data)**, DOI [10.24432/C5NC77](https://doi.org/10.24432/C5NC77). Use the original `german.data`, not the numerical recode. UCI identifies the data as CC BY 4.0; credit the UCI dataset and Hofmann, and describe transformations. Source SHA-256 `b21f3d81db8071257d5ff1deaeba1fd4303b62712e6fcc9715c7a86202cb5871`.
- **US Census Bureau 2024 ACS one-year Public Use Microdata Sample, California person file**, [release notice](https://www.census.gov/programs-surveys/acs/news/data-releases/2024/release.html), [public download listing](https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/), `csv_pca.zip` containing `psam_p06.csv` (SHA-256 of ZIP `fa3e473e13b09bb6d9f915c7f5c58b8405a8e48d22c43f30d43055a8a6c52882`). The [2024 data dictionary](https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_2024.txt) documents `RELSHIPP`; this is the same relationship field in the selected later vintage, not the old codebook. Census Bureau [website policies](https://www.census.gov/about/policies.html) and [data citation guidance](https://www.census.gov/about/policies/citation.html) were consulted; the bulk PUMS documentation does not give a separately named data license. The public bulk archive is accessed directly, not via the Census API or private information. Do not confuse the [folktables MIT software license](https://github.com/socialfoundations/folktables) with PUMS terms. Credit the Census Bureau and the ACSIncome task (Ding et al.) and document the time/place/subset; this analysis is not endorsed by the Census Bureau. Neither raw PUMS covariates nor original `SERIALNO` / `SPORDER` values are redistributed here.
- Exact names, downloads, live checksum guards, split/hash seeds, version bridge, train-only background and input field metadata: `shapstudy/data.py`. `case_index` is the position in the regenerated ordered split; for the probability and timing subsets it retains the index in the full test assignment. `work/*_assignments.parquet` and `work/*_data_manifest.json` resolve the original keys locally. Predictive fit definitions and model sources: `shapstudy/models.py` (scikit-learn `1.9.1`); design seeds by BLAKE2b key in `shapstudy/protocol.py` and each output attempt's `seed_hex`.

## Commands

Run from this directory (`analysis/` in the delivery repository), on Linux x86_64 with Python 3.11.2. Fetch Git LFS objects for delivered case/CSV assets (`git lfs pull`). No GPU. Each worker below is one CPU thread; make sure workers ≤ allocated physical CPUs.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -m shapstudy.data --fetch
python -m shapstudy.models --dataset german
python -m shapstudy.models --dataset acs
python -m shapstudy.replicate  # regenerate the originally locked ACS MLP scale in native fit precision

# Pinned author sources used for fidelity AUDITS only (not needed to run estimators).
mkdir -p work/upstream
git clone https://github.com/rtealwitter/leverageshap.git work/upstream/leverage
git -C work/upstream/leverage checkout 9702c2cc6386e13fca20b9caeb8747dedf253cef
git clone https://github.com/jeremy-goldwasser/feature-rankings.git work/upstream/rank
git -C work/upstream/rank checkout d87e3c7b5e41c1aa76583d02a9f47f2560126696
bash run_matrix.sh pilot 6
python -m shapstudy.pilot --finalize \
  --leverage-source work/upstream/leverage/leverageshap/estimators/sampling.py \
  --rank-source work/upstream/rank/HelperFiles/helper.py
python -m shapstudy.run calibrate
bash run_matrix.sh test 14  # 1 is also valid; allow substantially more elapsed time
bash run_matrix.sh timing 6
python -m shapstudy.summarize
python -m shapstudy.check work/results  # or 'results' to audit the distributed LFS evidence
python -m unittest discover -s tests -v
```

The MLP was fitted in float32. Its analysis scale was frozen from the original float32 training-score evaluation (IQR 3.3426736891269684), while the explanation game evaluates the same fixed weights in float64 for batch-shape stability. Direct double-score recomputation of the fit IQR differs by about 3e-7 score units; `replicate.py` verifies and reproduces the original float32 scale exactly on the recorded fit. No calibration or test outputs enter this step.

A regenerated run establishes a new local development lock from its own serialized fits and uncached timings; do not copy the published lock over regenerated fits with different hashes. With the same stack, `python -m shapstudy.check results --prepared work` also checks freshly regenerated assignments, data manifests, fitted-model bytes, and fit metadata other than the fit timers against the shipped lock. This is optional as a cross-platform check: byte equality is stronger than numerical equivalence. Performance timing is hardware/load-specific. For the paper's **published** pilot-tier selections, use the original `lock/development_lock.json` and held-out `results/tier.csv`; tier choices from re-timing may vary. Every other protocol choice is predeclared. Bootstraps use reproducible fixed case-level draws, calibration and test have distinct RNG domains, and all attempts are retained. The source files in the lock freeze the game, fits and run logic; the held-out result manifest names the inference producers and all released file checksums. Predictive scores, antithetic gates and conditional intervals are not calculated by the plotting code.

Time reported by the study distinguishes (1) fit/preprocessing, (2) pilot and calibration, (3) offline audit scored with exact-game caches, and (4) warm, encoded-input explainer timing without a case-coalition cache. The last is not end-to-end service latency or isolated gate cost; see `RUNTIMES.md` for precisely which operations the request timer includes. The pilot forecast in `PRETEST.md` is a budget estimate, not an observed final experiment time. Actual machine-run time and deviations are recorded in the delivered runtime ledger. The published artifact contains the full 16-repeat attempt table by condition, the exact case references, frozen calibration input scores and thresholds, every uncached timing request, and per-case policy sufficient statistics. The probability sensitivity is the same model and draws on 128 test cases; it is not a separate probability-trained fit.

## Producer map

| Computation | Main implementation | Output |
|---|---|---|
| Input download, split, background | `data.fetch`, `data.prepare`, `data.german`, `data.acs` | checked private source/assignment files + public `setup.json` |
| Fit and scores | `models.train`, `Encoder`, `export`, `Score.__call__` | fit summary, private fitted objects |
| Exact and numeric implementation checks | `game.exact_tree`, `game.exact_enumerate`, `pilot.audit_cell`, `pilot.audit_kernel`, `pilot.external_check`, `pilot.fixtures` | lock audit, exact references and pre-test timings |
| Sampled estimators, gate scores | `samplers.antithetic`, `kernel`, `leverage`, `rank_independent`, `verification` | full per-attempt Parquet |
| Frozen acceptance | `run.fit_threshold`, `run.apply_threshold`, `run.calibration` | `calibration_lock.json`, `calibration.parquet` |
| C1 and cost data | `summarize.basic`, `summarize.cost_tables`, `inference.cp` | `accuracy.csv`, `estimator_contrasts.csv`, `costs.csv`, `exact_costs.csv`, `two_run_costs.csv`, `tier.csv` |
| C2 | `summarize.repeat_agreement`, `summarize.modal_comparison` | `agreement.csv`, `modal.csv` |
| C3 | `summarize.policies`, `summarize.policy_metrics`, `inference.paired`, `inference.selective_decision` | `policies.csv`, `policy_contrasts.csv`, `curves.csv` |
| Practical, mechanism, scale | `run.attempt_row`, `run.pair_noise`, `summarize.practical_boundaries`, `summarize.scale_sensitivity` | `practical.csv`, `boundary.csv`, `scale.csv`, exact and joined case outputs |

The presentation component documents the scripts that render tables and figures from these artifacts. No intentionally withheld reference or result was sought or used. Development fixture numbers are validation checks only, not real-data findings.
