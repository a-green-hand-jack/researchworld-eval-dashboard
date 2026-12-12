# Reproduce the fixed-game SHAP audit

The study audits random explanations of **positive-class fitted probabilities** against exact whole-column, finite-background **interventional** Shapley values. A positive sign raises the named probability relative to the specified baseline; it is not a cause or a recommendation. See [`METHODS.md`](METHODS.md) for definitions and [`OUTPUTS.md`](OUTPUTS.md) for arrays and exhibit inputs.

## Environment and commands

Tested on Linux x86_64 (Intel Xeon Gold 6230 at nominal 2.10 GHz) with CPython 3.11.2 and single-threaded model fitting and inference. From this directory (`repro/`):

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m unittest discover -s tests -v
python -m shap_audit.data --raw raw
for dataset in german acs pima; do
  for model in forest mlp; do
    python -u -m shap_audit.run --raw raw --out rerun --dataset "$dataset" --model "$model"
  done
done
python -m shap_audit.analyze --runs rerun --out rerun-summary
python -m shap_audit.calibrate --runs rerun --summary rerun-summary/summary.csv --out rerun-summary
```

The six `run` calls can execute independently in separate single-CPU jobs. The optional `--pilot` runs two cases only for installation and timing checks; do not put pilots in a full run directory. Enrollment writes one `.npz` per completed cell atomically. If working from a Git checkout, run `git lfs pull` to materialize the supplied arrays and CSVs, rather than trying to read pointer text. Summaries contain timings (not byte-reproducible across machines); for numeric comparisons allow floating-point reductions to differ in their last digits. The measured total CPU and per-cell elapsed times are in `results/summary/resource-summary.json` and `results/summary/models.csv`: 0.813 CPU hours across the six main runs, with the longest cell (German forest) taking 34.6 elapsed minutes on one core. For rerunning on other CPUs, allow roughly one to two CPU hours (planning estimate). The separate reference validation took 40.5 CPU seconds on the same machine. RAM and storage needs are well below 6 GB per job and 1 GB total; source files are downloaded, not redistributed.

## Public data and provenance

`shap_audit/data.py:SOURCES` contains the download URLs, filenames and exact SHA-256 values; the downloader validates each archive/input before use. Raw row identifiers in outputs are zero-based source record ordinals (header is not a row).

- **Statlog German Credit** (UCI ID 144, DOI [10.24432/C5NC77](https://doi.org/10.24432/C5NC77); dataset page states CC BY 4.0). File `german.data` from the UCI ZIP, all 1,000 records and 20 original fields. Original label 2 (“bad risk”) is the positive class. This is a historical benchmark, not a deployable credit model.
- **ACSIncome, California 2024**, ACS PUMS 1-year person file `psam_p06.csv`, distributed by the U.S. Census Bureau. Use the folktables 0.0.12 ACSIncome rule `AGEP>16`, `PINCP>100`, `WKHP>0`, `PWGTP>=1`, target `PINCP>50000` on the reported PINCP field (no further `ADJINC` adjustment). Use the ten ACSIncome fields, substituting the current PUMS relationship field `RELSHIPP` for older `RELP`. `SERIALNO` is used only for household split/selection; it is not a predictor or exported. Survey weights are not used beyond filtering. Reviewed the Bureau’s [open data policy](https://www.census.gov/about/policies/open-gov/open-data.html), which describes public data sharing and distinguishes restricted data. This uses public-use records and does not redistribute raw microdata or attempt reidentification. Folktables code is not needed at runtime; `data.py` spells out the verified task definition. See Ding et al., *Retiring Adult* (2021).
- **Pima Indians Diabetes** (OpenML ID 37, version 1; OpenML lists “Public”). All 768 rows with eight numeric fields; `tested_positive` is positive. Zero values of glucose, blood pressure, skin thickness, insulin and BMI are treated as missing and imputed from the training data. This is an archival small-data contrast, not evidence for clinical use, screening, or any generalization to the community named by the dataset.

## Deviations and checks

Two initial German/ACS smoke jobs stopped at import on a stray `PY` token in `game.py`; the three subsequent pilot invocations stopped at import on the same kind of token in `estimate.py`. Both tokens were removed. A fresh two-row pilot for each dataset/model completed; pilots and failed runs were not used as evidence. A shell timeout obscured the status of the fourth submission (ACS/MLP), which actually registered and succeeded. Resubmission ran the same frozen configuration with the same seeds. The archived ACS/MLP file is the later successful write (run CPU time 66.374 s), not a selection based on accuracy. The earlier 65.036 s duplicate is excluded from the six-cell audit resource total and contributes no additional observations. No registered full job was terminated by the submission timeout. ACS uses a household-grouped split to avoid cross-partition household leakage, and all 192 audited ACS persons represent distinct households. No withheld study was sought, or encountered during use of the supplied starting references. `tests/test_estimators.py` checks an analytic game, exhaustive enumeration against grouped forest and MLP exact references, optimized KernelSHAP against SHAP 0.50.0 with regularization off, paired permutation under a quadratic game, and leverage/kernel sampling caps and complements. The full audit additionally verifies efficiency for every estimate and reference, reference panel efficiency, and numerical agreement of standalone repeated-mask and deduplicated predictions on the timing fixture. `python -m shap_audit.check_reference --raw raw --out reference-check.json` separately retrains the same models and compares the reference paths to full original-player coalition enumeration on the first two real audit cases per cell. For German, the check uses the first two primary background rows to make a full 20-player sweep tractable; ACS and Pima use all 32. This validation is not used to compute any success rates.
