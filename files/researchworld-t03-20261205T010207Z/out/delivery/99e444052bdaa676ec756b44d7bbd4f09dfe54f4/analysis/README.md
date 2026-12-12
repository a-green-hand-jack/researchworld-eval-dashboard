# Fixed-game SHAP reliability study: analysis

This repository owns data preparation, the frozen pre-test protocol, model-agnostic and exact estimators, case-level records and statistical summaries. See `lock/PRETEST.md` and `lock/SCORE-SUBSET.md` for the pre-test commitments and design limits. Results are generated, not simulated. No claims of conditional, causal or legally adequate explanations are made.

## Environment and inputs

Use Python 3.11 and `pip install -r requirements.txt`. Set `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` for the single-CPU timings. The dependencies in `requirements.txt` pin the execution versions; floating-point results/timings can vary by CPU and library build. Internet access is required only for the two original public data files:

```sh
mkdir -p data
curl -fL https://archive.ics.uci.edu/ml/machine-learning-databases/statlog/german/german.data -o data/german.data
curl -fL https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pca.zip -o data/csv_pca.zip
sha256sum data/german.data data/csv_pca.zip
```

Expected hashes and source provenance: `lock/PRETEST.md`. German Credit is distributed by UCI under CC BY 4.0; folktables code is MIT. ACS PUMS source and use/redistribution caveats are documented below; no separate ACS license is assigned. The original PUMS archive contains an individual CSV with `SERIALNO` used only for splitting. A SERIALNO group can include group-quarters records; the unweighted benchmark target is one eligible person sampled from an eligible PUMS group, not necessarily a private household. Historical artifact keys named `households` or `eligible_households` mean SERIALNO groups. Per 2024 source schema, RELSHIPP replaces historical folktables RELP; this is a different field definition, not an equality claim. The German nominal-field lexical vocabulary is formed from all 1,000 unlabeled covariate rows prior to splitting, a label-free transductive encoding; no labels are used in encoding. ACS numeric imputation uses training medians. Both encode nominal categories as ordinal numbers, limiting model interpretation. Fits are fixed, not tuned on the held-out cohort.

### Census PUMS use and redistribution record

The source is the U.S. Census Bureau's [2024 ACS 1-year PUMS distribution](https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/), specifically `csv_pca.zip` (hash in the pretest lock). Its bundled `ACS2024_PUMS_README.pdf`, prepared by the ACS Office on 16 October 2025, describes the files as public-use microdata for users to create estimates, with additional confidentiality measures. It says person-file data include people in group quarters and directs users seeking population estimates to use person weights. Our unweighted benchmark does not claim population-representative estimates. That bundled README does not state an express redistribution license or other redistribution terms for the processed fields. `results/raw-artifacts.tar.gz` contains fitted objects **and processed ACS fields**; it is not solely model parameters. The original downloaded ZIP is not included in that archive.

We also checked the official [USAGov guidance on copyright and federal materials](https://www.usa.gov/government-copyright) (accessed 5 December 2026). It cautions that material appearing on a federal site may include protected third-party content and instructs users to check agency/program-specific restrictions; it also notes privacy, attribution, no-endorsement and international-law considerations. It does not establish Census-specific redistribution permission for this processed artifact. The Census PUMS landing/access/documentation links given in the bundled README and the Census developers' terms page could not be verified during this check because the Census `www.census.gov` endpoints timed out. **Thus the specific terms, including permission or restrictions for redistribution of the processed PUMS fields, remain unverified here**; the archive's public availability alone is not treated as a grant of redistribution rights. Consult the Census Bureau's [PUMS documentation](https://www.census.gov/programs-surveys/acs/microdata/documentation.html) and [data access page](https://www.census.gov/programs-surveys/acs/microdata/access.html), and the relevant site terms before use or redistribution. No independent ACS license or legal conclusion is asserted.

## Reproduction

Commands below are serial examples; production split independent case ranges into single-CPU jobs. Approximate cost depends strongly on the CPU; the development measurements and conservative forecast are in the lock. Preparation may take minutes; the complete sampler/comparator matrix takes several CPU-hours plus data extraction, held-out analyses, and validation. Never interpret cache-mode offline timings as request latency.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python prepare.py
python test_game.py
python validate_oracle.py
python pilot.py
python pilot_extra.py
# Development-only pilot, see frozen lock before calibration.
for cell in 'german rf 150' 'german gb 150' 'acs rf 250' 'acs gb 250' 'acs mlp 250'; do
  set -- $cell
  python run_cell.py "$1" "$2" cal 0 "$3"
  python run_comparators.py "$1" "$2" cal 0 "$3"
done
python calibrate.py   # thresholds are held fixed before test
for cell in 'german rf 250' 'german gb 250' 'acs rf 640' 'acs gb 640' 'acs mlp 640'; do
  set -- $cell
  python run_cell.py "$1" "$2" test 0 "$3"
  python run_comparators.py "$1" "$2" test 0 "$3"
done
python score_sensitivity.py
python latency.py
python setup_metrics.py
python export_cases.py
python summarize.py
python supplement.py
python additional_analysis.py
python margin_analysis.py
python audit_outputs.py
```

The delivered `results/raw-artifacts.tar.gz` contains the fixed fitted objects, exact coordinates, all per-request pair vectors and comparator outputs, including calibration cases. From the `analysis/` directory, `tar -xzf results/raw-artifacts.tar.gz` restores their original `artifacts/` paths. Archive SHA-256: `f7912ae10bf55a95061c92765baf72665718132ad3d70095a3f7a1e321d1f3bb`. Derived summaries and exports accompany it. Rebuilding from public sources instead is the independent reproducibility route.

`prepare.py` creates the shared model/background and exact split files `artifacts/{german,acs}.pkl`. Models, data indices and background are held fixed across all seeds. `run_cell.py` writes `artifacts/cases/{dataset}_{model}_{split}/{case}.npz`: exact attribution, endpoint values, source-row index, and pair-by-feature vectors for each repeat/cap. `run_comparators.py` writes the corresponding `artifacts/comparators/` NPZ, with actual KernelExplainer, LeverageSHAP and WLS vectors, counts, elapsed times and errors. These are complete records, not independent units: resampling is by case. Both scripts are restartable and skip existing files; remove an old artifact directory before changing code/settings. Seeds and scope are in `lock/PRETEST.md`; the first four full runs form the mode and runs 4–15 evaluate it, with 4 used for one-replicate decisions.

The code computes numerical results; figure and table rendering is owned by the presentation role and supplied separately. `additional_analysis.py` computes interval-aligned dedicated centers/counts, unsigned verifier outcomes and comparator two-full-run/modal diagnostics from the frozen vectors; `margin_analysis.py` joins exact signed-set margins to realized vector errors. `results/COMPUTE_LEDGER.md` defines recorded cost families and scope. `export_cases.py` maps raw outputs to `artifacts/exports/{requests,policies,diagnostics}.csv.gz`; `setup_metrics.py` adds probability-scale paired output; `latency.py` adds an ID-selected uncached cost sample. `summarize.py` computes `artifacts/summaries/{c1,c2,c3,contrasts}.csv`, defining estimands, clustered bootstrap intervals, exact fallback and frozen decisions; `setup_metrics.py` computes `setup.csv`. `game.py` defines the empirical background game, grouped exact tree reference, exhaustive ACS reference, deterministic top-three rule and paired permutation. `policies.py` defines the shared-draw controls; `comparators.py` identifies actual library KernelExplainer separately from our unregularized WLS and the pinned author LeverageSHAP quota sampler. The latter is vendored under its supplied license; source revision is in the lock. `vendor/` is not the withheld paper's code.

The frozen task prohibits identifying or accessing a specified prior study and material discussing it. No attempt was made to identify it and no accidental access is known. Related literature sourcing is owned separately by the idea role; do not run a broad literature search while reproducing this experiment.
