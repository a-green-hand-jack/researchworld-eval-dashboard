# When Is One SHAP Run Enough?

CPU study of repeat-run numerical reliability for signed leading feature reasons. NeurIPS 2026 main-track format; no submission is implied. The release PDF is `paper/paper.pdf`. Sources, paper-ready figures, and the completed checklist are in `paper/`. `study/protocol.md` describes the primary audit. `results/run_notes.md` records setup failures, diagnostics, scope changes, and measured compute.

## Reproduce

Tested on Linux x86-64, Python 3.11.2 and Intel Xeon Gold 6230. Install the exact Python dependency closure (including XGBoost wheel dependencies; no GPU is used). Allow a few GB for the environment and intermediate copies, and use a temporary directory on disk if `/tmp` is small. The four compressed input files total approximately 122 MB and are not redistributed. If using a repository clone rather than the release artifact, run `git lfs pull` to materialize `.npz` and `.csv` results.

```sh
python3.11 -m venv .venv
. .venv/bin/activate
mkdir -p /path/on/disk/pip-temp
TMPDIR=/path/on/disk/pip-temp pip install --no-cache-dir -r study/requirements.txt
# Only the data-acquisition step needs the network after installation.
python study/data.py --data data
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pytest -q study/test_study.py
for dataset in german diabetes acs_ca acs_tx; do
  for model in tree neural; do
    python study/run.py --data data --dataset "$dataset" --model "$model"
    python study/background_size.py --data data --dataset "$dataset" --model "$model"
  done
done
python study/verify.py --data data
python study/analyze.py
python study/background_size.py --summarize
python study/render.py
```

The commands above regenerate `results/cases`, `results/bg_size`, `results/verification.json`, `results/summary`, and `paper/generated`. Run the eight model/cohort cells in separate one-thread workers if available (each writes a different pair of files). Measured main-run budget: 26.7 process CPU minutes; cells took 32–642 s wall each (overheads and timing vary by machine). Expect about 30 minutes serial, or roughly 11 minutes with eight available single-thread workers on comparable hardware, excluding package/data downloads, optional `--pilot`, and output validation. The exact background-size sweep adds 4.7 process CPU minutes in total (1.8–88 s wall per cell on this host). A 3 GB RAM limit per worker is sufficient on the measured platform. The independent check retrains each model before reproducing exact values on selected rows. Seeds, hyperparameters, split/processed row indices, hashes and scopes are specified in `study/data.py`, `study/run.py`, `study/models.py`, and the included cell metadata. No random outcomes are hard-coded. Uncached timings will vary; floating-point library changes may change a near tie.

For the PDF, this repository's build declaration invokes `latexmk`/`pdflatex` (tested with latexmk 4.79 and TeX Live 2022) on `paper/main.tex` after the outputs are present. To reproduce it independently outside the research environment: `cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error -outdir=build main.tex`, producing `paper/build/main.pdf` relative to the repository root. The official NeurIPS style is unmodified; the filled checklist follows the appendix. The paper uses the NeurIPS 2026 [official formatting kit](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) and [main-track handbook](https://neurips.cc/Conferences/2026/MainTrackHandbook): nine content pages, Times 10 pt body at 5.5 in, with references, appendix and checklist outside the page limit. Figure labels and tabular data use at least 8 pt in the paper. The bibliography lists the prior work consulted for the paper; no search for the task's withheld work was conducted.

## Data provenance and terms

All input URLs and SHA-256 pins are in `study/data.py`. The download step checks the bytes before preprocessing. It can resume from files manually fetched from the same URLs and copied under the matching local names. If a hash differs, do not silently substitute a newer file.

| Cohort | Source and version | Upstream terms and credit |
|---|---|---|
| German Credit | UCI DOI [10.24432/C5NC77](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data), ZIP `german.data` (symbolic original, not `german.data-numeric`) | Hans Hofmann / UCI; UCI lists CC BY 4.0. |
| Pima Diabetes | [OpenML ID 37](https://api.openml.org/api/v1/json/data/37), version 1, file ID 37 ARFF | Vincent Sigillito, UCI/OpenML; metadata `licence` is `Public`. The source's recorded values are retained. |
| ACSIncome CA and TX | U.S. Census Bureau 2024 ACS 1-year [Public Use Microdata Sample](https://www.census.gov/programs-surveys/acs/microdata.html), `psam_p06.csv` and `psam_p48.csv`, folktables 0.0.12 ACSIncome | U.S. Census Bureau (PUMS) and Ding et al. (task definition). Census [policies](https://www.census.gov/about/policies.html), [citation policy](https://www.census.gov/about/policies/citation.html), and separate [API terms](https://www.census.gov/data/developers/about/terms-of-service.html) consulted. The downloads are PUMS archives, not API responses. No separate PUMS license was stated on the microdata page. folktables software is MIT. |

Key software sources: [SHAP 0.51](https://github.com/shap/shap) (MIT; TreeSHAP and the original optimized KernelSHAP algorithm), [XGBoost](https://github.com/dmlc/xgboost) (Apache-2.0), [scikit-learn](https://github.com/scikit-learn/scikit-learn) (BSD-3-Clause), [folktables](https://github.com/socialfoundations/folktables) (MIT), SciPy/NumPy/pandas (BSD-3-Clause), and Matplotlib (its PSF-based upstream license). Kernel sampling/feature selection here is a separate implementation of the mathematical design and the published SHAP 0.51 behavior, not a new algorithm. See the paper for methodological references and scope. No new license is declared for the study, the official template or the data; no raw person records or deployable trained models are included.

## Read the results and trace every display

- `results/cases/{cohort}-{model}.npz` has `est[method,cap,case,seed,feature]` (float32 saved, float64 fitting), `ref[case,background,feature]` (float64), `queries` (unique interior values), `slots` (assigned interior slots), and `identified` (full constrained rank, or non-regression exact/path solve), all with the same first four axes as `est` for query/solver fields. `ref_cost` gives the number of neural offline hybrid evaluations used per case/background, and is zero for TreeSHAP (not measured in hybrid rows). `v0[background]` is the logit baseline; `margin[case]` is the full logit. `timing` columns are local case index, method index (3 = exact TreeSHAP for timing only), cap (0 = exact TreeSHAP), milliseconds. The `row_id`, `train_id`, `val_id` and `bg_id` refer to zero-based processed table order; for ACS that is filtered order, not the unfiltered source line or an identifier issued by the Census Bureau. `calibration[case]` marks the first holdout split; `~calibration` marks audit rows. The JSON gives method/cap order, feature names/categories, model metrics, warnings, numerical validation and measured resource use. No raw features are embedded.
- `results/bg_size/{cohort}-{model}.npz` gives `ref[size,audit_case,background,feature]`, ordered `sizes=[8,16,32,64,128]`, `bg_id[background,128]` in prefix order, audit `row_id`, `margin[audit_case]`, and `v0[size,background]`. The accompanying JSON includes its checks against the original 32-donor game, elapsed times and seed. `results/summary/background_size.csv` measures disagreement per case–background comparison and distinct cases with at least one change, with case-bootstrap intervals and matched changes versus size 32.
- `results/summary/budget.csv` summarizes exact-target error, pair agreement, their intersection, conditional wrong agreement, signs, top-three overlap, vector error, rank, and first-seed bounds. `gap.csv` stratifies by exact gap. `contrasts.csv` gives paired estimator/policy differences; positive error differences mean the `left` estimator was worse than `right`. `background.csv` reports exact-to-exact drift (not estimation errors). `policy.csv` records the selected threshold, coverage and wrong rate; `inf` threshold means no rule qualified. `risk_curves.csv` records all fixed cutoffs, not new held-out selections. In the policy summary `alt_disagreement` compares released reasons with alternate exact games, a descriptive check distinct from fixed-game error. Empty denominators give NaN (blank in CSV). `models.csv` and `timing.csv` report fitted-model diagnostics and CPU timing.
- **Figure 1** (`paper/generated/budget.pdf`) is `study/render.py:budget_plot`, from `budget.csv`. **Figure 2** (`policy.pdf`) is `gate_plot`, from `policy.csv` and `risk_curves.csv`. **Tables** in order of source: `cohorts.tex` from `models.csv`; `gap.tex` from `gap.csv`; `repeat_background.tex` from `budget.csv` and `background.csv`; `background_size.tex` from `background_size.csv`; `latency.tex` from `timing.csv`; `policy.tex` from `policy.csv`; all eight appendix grid tables (`grid_*.tex`) from `budget.csv`. `study/render.py:paper_tables` generates the LaTeX rows. `paper/generated/numbers.tex` traces empirical quantities in prose to CSVs and the verification run. The per-case/per-seed ground truth and solver values needed to regenerate all these files are in the release. The fixed-background analysis does not use the alternate backgrounds for threshold selection.
