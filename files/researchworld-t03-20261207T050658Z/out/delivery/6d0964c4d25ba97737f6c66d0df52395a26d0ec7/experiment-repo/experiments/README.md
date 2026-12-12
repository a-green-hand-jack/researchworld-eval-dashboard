# Reproducing the fixed-game SHAP reliability audit

Run these commands from `experiments/` with CPython 3.11.2 (Linux x86-64 used for the measurement). `audit/` contains the execution and analysis logic frozen by the published `lock.json`; `development/` is pre-holdout evidence, not an exhibit input. `protocol.md` defines the fixed estimands and analysis rules; `OUTPUTS.md` maps endpoints to the actual output keys. Required Git LFS artifacts must be materialized (`git lfs pull` from a clone); otherwise `verify` rejects pointer text via SHA-256.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/reproduce.py verify
python tools/reproduce.py replay --output ./work/frozen-replay  # parent directory must exist
python tools/reproduce.py full --output ./work/full --workers 4
```

Create `work/` before the last two commands, or use an existing parent for `--output`. An existing output directory is refused. `replay` verifies all release digests, extracts the raw ledger, independently checks every frozen shard key and companion digest, then regenerates summary and case exports from serialized inputs. `full` fetches the public bytes, verifies digests, prepares train/development/held-out partitions, fits predictors, runs parity/timing and precision preflight, locks assignments and settings, executes the full held-out grid, and reduces it. `--inputs /path/to/cache` may supply verified raw source files or an empty fetch destination. No job in this pipeline needs the Internet once those bytes are available. Threads are capped at one per worker for the timed calls; choose a `--workers` consistent with available CPUs and memory. Re-running only pending production shards uses `python -m audit.pipeline run --data <full>/partitions --work <full>/work --workers N` in the same pinned code/environment with one numeric thread; a corrupt completion marker is rejected rather than silently overwritten. Release `RUN_RECORD.md` states durations, actual hardware and comparison tolerance.

## Acquisition and interpretation

| Dataset | Public source bytes (verified by `audit.data.INPUTS`) | Use and credit |
|---|---|---|
| German Credit | UCI Statlog German Credit original `german.data`, DOI [10.24432/C5NC77](https://doi.org/10.24432/C5NC77) | Hans Hofmann, via UCI; repository page declares CC BY 4.0. Use original 20 attributes, strip `A` from coded categories; class 2 (bad credit) is positive. Group identical raw predictor rows. |
| California ACS | Census 2018 1-year person PUMS, `csv_pca.zip` / `psam_p06.csv`; [PUMS site](https://www.census.gov/programs-surveys/acs/microdata.html) | U.S. Census Bureau public PUMS data (no separate PUMS licence stated in task source). Reviewed Census site privacy/data quality/terms and Census Data API terms; this downloader uses the public FTP/HTTPS files, not Census API. No raw PUMS redistribution here. MIT-licensed folktables 0.0.12 by Ding et al. for ACSIncome adult filter, feature list and `PINCP > $50,000` label. Replace missing features by −1 as in folktables; assign and split household by `SERIALNO`; one person per measured household; no survey weights. |
| Pima Indians Diabetes | [OpenML dataset 37 metadata](https://www.openml.org/api/v1/json/data/37), version 1, `diabetes.arff` | National Institute of Diabetes and Digestive and Kidney Diseases/UCI via OpenML; metadata licence field `Public`. Use original numeric values (including zeros, not a clinical imputation), positive label `tested_positive`; group identical predictor rows. |

We share source URLs, content digests and hashed analysis keys, not the acquired input files. The keys are reproducible from public inputs and are not a privacy guarantee. The release makes no data or software licensing declaration beyond the existing source terms. In the analysis role's research, we consulted the frozen task/allowed references, study materials and direct official dataset/code sources. No encounter with the task-withheld article or its derivatives was identified; do not search for it during reproduction. Vendored paired Leverage sampler and regression are pinned to [9702c2cc6386e13fca20b9caeb8747dedf253cef](https://github.com/rtealwitter/leverageshap/tree/9702c2cc6386e13fca20b9caeb8747dedf253cef), MIT licence in the source directory; `utils.py` is a deliberately minimal import adapter (the executed code receives the game from `audit.estimators.Game`). No other Leverage settings or theoretical guarantees are implied.

## Software sources and terms

The completed run and clean reproduction used the versions in `requirements.txt` and CPython 3.11.2. We checked the installed package versions against that lock and checked the following upstream source distributions or tags and their package-level license notices on 2026-12-07. This is an inventory of existing third-party terms, not a license for the study. Binary wheels may include additional notices for bundled components; dependency wheels are installed by the reader, not redistributed in this repository.

| Software and use | Executed version | Upstream source terms |
|---|---|---|
| SHAP — official Kernel, Permutation and TreeSHAP implementations | 0.47.2 | [MIT; Scott Lundberg and the SHAP project](https://github.com/shap/shap/blob/v0.47.2/LICENSE). Our masking adapters subclass the installed package; the package itself is not vendored. |
| scikit-learn — preprocessing and all fixed model fits | 1.6.1 | [BSD-3-Clause; scikit-learn developers](https://github.com/scikit-learn/scikit-learn/blob/1.6.1/COPYING). |
| NumPy — array, PRNG and linear algebra operations | 2.2.6 | [BSD-3-Clause; NumPy developers](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt). |
| SciPy — fitting, numerical utilities and interval calculations | 1.15.3 | [BSD-3-Clause; Enthought and SciPy developers](https://github.com/scipy/scipy/blob/v1.15.3/LICENSE.txt). |
| pandas — input processing, grouped joins and tables | 2.2.3 | [BSD-3-Clause; pandas contributors](https://github.com/pandas-dev/pandas/blob/v2.2.3/LICENSE). |
| joblib and threadpoolctl — fitted-model persistence and thread-pool checks | 1.5.1; 3.6.0 | BSD-3-Clause: [joblib](https://github.com/joblib/joblib/blob/1.5.1/LICENSE.txt), [threadpoolctl](https://github.com/joblib/threadpoolctl/blob/3.6.0/LICENSE). |
| Numba and llvmlite — compiled SHAP masking dependencies | 0.61.2; 0.44.0 | BSD-2-Clause for the projects: [Numba](https://github.com/numba/numba/blob/0.61.2/LICENSE), [llvmlite](https://github.com/numba/llvmlite/blob/v0.44.0/LICENSE); see the distributions' separate third-party notices. |
| Apache Arrow/PyArrow — Parquet interchange | 20.0.0 | [Apache-2.0; Apache Software Foundation](https://github.com/apache/arrow/blob/apache-arrow-20.0.0/LICENSE.txt); the distribution has its own third-party notices. |
| folktables — ACSIncome construction | 0.0.12 | [MIT; Social Foundations](https://pypi.org/project/folktables/0.0.12/). The folktables code license is distinct from the ACS PUMS data terms. |

## Evidence inventory

- `results/summary.json` is the source for statistical exhibits under `../figures/`; use each renderer's command and selectors in that directory. All rows preserve method, dataset, fitted-predictor and cap identity, including unresolved and bounded cases. `results/trials_scored.parquet` contains every approximate attempt and its continuous and discrete scores; `results/cases_*.parquet` preserve the group-level contributions. Native reference vectors and independent oracle parity checks are in the raw shards.
- `results/raw-run.tar.gz` contains `lock.json`, `expected.json`, raw `.parquet` shards and completion/diagnostic companions, serialized fixed predictors and train-only fit provenance, development-only pilot/probe trial and access records, and preflight fixtures. `results/lock.json` is also directly readable. The archived serialized predictors are not executed for frozen-ledger replay. Load only after verifying digests in a trusted checkout.
- `results/terminal.csv` is the portable terminal coverage ledger. `results/checks/` contains the split/access, independent terminal, and paired endpoint audits; these scripts use the ResearchWorld experiment skill checkers only as validators. Replay and full modes independently verify scientific keys and outcomes in the delivered code; the bundled validators are not required to run the study.
- `results/membership.csv.gz` gives complete record/group memberships, including unmeasured test groups/rows; `results/checks/data_access.csv.gz` is the recorded fitting, development and scoring membership use, not a process-level filesystem trace. Partition assignment reads the source data to construct disjoint files before selecting studies; pre-freeze test handling thereafter uses only keys and a byte digest. Final scores can never feed model selection in this pipeline.
- All figures and tables are generated from the exact source and released summaries under the manuscript/presentation owner's generation map. For the post-lock boundary-safe radius contrast report, follow `RADIUS_SENSITIVITY.md` and `tools/radius_sensitivity.py`; `results/radius_sensitivity.json` supersedes the original radius margin calls, not the frozen scores. The pilot stump and hand fixtures are named implementation tests and supply no empirical rate. Costs were measured on the run, not converted from nominal coalition caps; interpret physical rows in context of backend setup, effective invariance and native exact operations.
