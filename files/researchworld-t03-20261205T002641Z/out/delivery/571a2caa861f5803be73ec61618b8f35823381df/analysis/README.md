# Reproducing the fixed-budget SHAP audit

Run from this directory with Python 3.11, CPU only, and Git LFS data fetched. `results/` contains the measured release artifacts and the pre-test locks and fixed fits. Held-out attempts never read the released results, references, or derived summaries. See [PRETEST.md](PRETEST.md) for comparator fidelity and the development lock, [OUTPUTS.md](OUTPUTS.md) for paths, [EVIDENCE.md](EVIDENCE.md) for functions and denominators, [RESULTS.md](RESULTS.md) for the held-out findings, and [RESOURCES.md](RESOURCES.md) for the verified wheel lock, memory probes and evidence size. The model audit is conditional on a fixed fit and fixed empirical marginal background on each dataset.

```sh
git lfs pull
python3.11 -m venv /path/to/shap-audit-env
. /path/to/shap-audit-env/bin/activate
python -m pip install --only-binary=:all: -r requirements.txt
python -m pip check
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 BLIS_NUM_THREADS=1
python -m shap_audit.selftest
bash reproduce.sh /path/to/raw-archives /path/to/new-work locked
```

`locked` uses the archived fit artifacts and the original development timing/tier lock. It reconstructs the raw-data cohorts and reruns calibration, verifying the cohort manifest and policy lock before running test outcomes. Use `refit` to rerun fitting and compare against the recorded fits. In the clean replay the MLP pickle differed, while all arrays and flags used for inference matched; `verify_refit.py` tests that equality before canonicalizing the pickle to satisfy the byte-level lock. Other learned-fit or calibration changes stop a recorded-lock replay. Libraries and hardware may affect fitted parameters or timings. The model bundle is trusted executable Python serialization: load only the recorded release blobs matching the lock; the `refit`/`fresh` modes need no archived model object. Use `fresh` for a fresh CPU timing pilot and lock on another platform, which can change time-tier caps and the pre-test feasibility fallback. Benchmark latencies naturally vary by hardware, load and scheduling. The measured aggregate process CPU time for each stage and final aggregation is in `results/summary/compute.json`; it is a better wall-clock planning guide than package defaults. Disk usage includes working and release copies if both kept. The Linux x86-64 / Python 3.11 reproduction lock is `requirements.txt`. Its measured core versions match `results/summary/compute.json`; see `RESOURCES.md` for what was checked in a fresh environment.

## Data acquisition and source terms

Raw source archives are not copied into the delivery. `cohorts.acquire` downloads the following public archives if missing, never disables TLS verification, and rejects any other byte revision; place the named archives in the raw directory to use them offline.

| Source | Member and role | Retrieval / conditions |
|---|---|---|
| [UCI Statlog (German Credit Data)](https://doi.org/10.24432/C5NC77), original symbolic version | `statlog.zip`, `german.data`; 1,000 rows, 20 original fields (not the derived 24-column `german.data-numeric`). Read UCI's `german.doc` for field definitions and label codes. | [UCI ZIP](https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip); repository page lists CC BY 4.0 and last update 2023-08-10. The supplied research endpoint, not UCI's unequal credit-decision classification cost matrix, controls reliability decisions. |
| [US Census ACS PUMS public-use data](https://www.census.gov/programs-surveys/acs/microdata/access.html), California person records, 2024 1-Year | `csv_pca_2024.zip`, `psam_p06.csv`, `STATE=06`; [2024 PUMS documentation](https://www.census.gov/programs-surveys/acs/microdata/documentation.2024.html), with the `RELSHIPP` and `SERIALNO` definitions checked against the [2024 data dictionary](https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_2024.txt). | [Census ZIP](https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip), public FTP-over-HTTPS, no API token or account. See Census [site policies](https://www.census.gov/about/policies.html) and PUMS access page. These are public-use microdata and the linked access/documentation pages do not give a separate software license for them. No ACS weights or restricted Census product are used. |
| [folktables 0.0.12](https://pypi.org/project/folktables/0.0.12/) | MIT-licensed software; use ACSIncome's feature specification (mapped to the 2024 relationship name), adult eligibility filter and original income target, not a synthetic proxy or an older data vintage. | The study's further restriction to housing-unit households makes the evaluation unit one eligible person per sampled household; this is not a complex-survey weighted estimate. |

Archive SHA-256, exact source URLs and local member names: `results/manifests/cohorts.json` and `results/pretest_lock.json`. The published cohort manifest gives study IDs and the exact split order, without the source-person IDs, raw `SERIALNO`, or covariates. Rebuild the private working manifest from pinned source archives with `cohorts`; local processing uses German source row number or ACS `SERIALNO:SPORDER` as split/seed keys but never as features. Public study IDs are deterministic split ordinals: background cases retain the fit ID, score-scale cases retain the test ID. These are reproducibility identifiers, not an anonymization guarantee against someone regenerating the cohort from public data. No search for the withheld study, its title, or secondary discussion was performed; no accidental access to such material is known. Source inspection was limited to the benchmark sources/public documentation and the known comparator works and repositories in the research plan.

## Staged and parallel runs

Use an absolute scratch `WORK` and `RAW` path. `evaluate` workers use one numeric thread; independent fit, test and model/cap/slice jobs can be run concurrently on separate CPUs. Never launch two writers for the same shard. Tests were run with model/cap parallelism and contiguous case slices, all at the same request caps and independent phase-specific seeds. For example:

```sh
python -m shap_audit.cohorts --raw "$RAW" --work "$WORK" --fetch
python -m shap_audit.models --work "$WORK"
# Development: run for each of german/rf_prob, german/boost_raw,
# acs/rf_prob, acs/boost_raw, acs/mlp_raw, acs/boost_prob.
python -m shap_audit.evaluate both --work "$WORK" --stage pilot --dataset german --model rf_prob
python -m shap_audit.pretest --work "$WORK"
# Calibration: run for each of the five primary models, never boost_prob.
python -m shap_audit.evaluate attempts --work "$WORK" --stage cal --dataset german --model rf_prob
python -m shap_audit.calibrate --work "$WORK"
# Test (example with one exact reference and independent estimator shards):
python -m shap_audit.evaluate reference --work "$WORK" --stage test --dataset german --model rf_prob
python -m shap_audit.evaluate attempts --work "$WORK" --stage test --dataset german --model rf_prob --p 2 8
python -m shap_audit.evaluate attempts --work "$WORK" --stage test --dataset german --model rf_prob --p 24 --start 0 --stop 125
python -m shap_audit.evaluate attempts --work "$WORK" --stage test --dataset german --model rf_prob --p 24 --start 125 --stop 250
# Repeat the test stage for the other four primary cells; both = reference and all attempts.
python -m shap_audit.evaluate both --work "$WORK" --stage scale --dataset acs --model boost_prob
python -m shap_audit.summarize --work "$WORK"
```

The run pipeline validates the locks and model artifacts before allowing test scoring, refuses to overwrite a complete shard, and verifies exact per-case and replicate coverage when aggregating. `python -m shap_audit.publish --work "$WORK" --out /path/to/new-public-results --scope full` constructs the release-only bundle: it substitutes study IDs, removes private group IDs, and records the numerical policy/tie draws needed to replay summaries without any raw source IDs. To rebuild summary tables **without** re-running any predictors or loading private raw data, replay the exported evidence or use the supplied `results/summary/` directly. Replay verifies all CSV checksums and the focal decision data, excluding only the separately measured aggregation timing. A result CSV uses a blank for an undefined estimate (the denominator is zero); that is not a zero risk. Paper figure/table rendering paths are maintained by the presentation owner and the top-level paper instructions.

```sh
python -m shap_audit.replay --bundle results --work /path/to/empty-replay-directory
python -m shap_audit.validate_bundle --bundle results --out /path/to/accounting-check.json
```

The initial development smoke reruns replaced CLI-dependent serialized wrappers with portable sklearn estimator payloads and warmed encoder dispatch on a train-only row before timing. The ACS MLP forward score was promoted to float64 from fixed fitted float32 parameters before locking, so batch shape does not introduce single-precision game drift. No calibration or test outcome was used for these changes. Pilot measurement files predate the additional fail-if-over-cap and extended-reference guards; their recorded requests were all within cap and passed the coordinate checks. `selftest` exercises the extended traversal, deterministic tie cases, formula checks and degenerate interval handling as distinct software validations. Every held-out issued request has a record; any non-deliveries and notices at measured settings are listed in `summary/failures.csv` as well as in the raw shards.
