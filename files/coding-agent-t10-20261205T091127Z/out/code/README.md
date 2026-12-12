# Fixed binary predictor, exact prevalence intervals

**Deliverables:** `paper/paper.pdf`, and the editable NeurIPS 2026 main-track source in `paper/`. The paper has six main-text pages, plus references, appendices and the filled official checklist. The archive contains the materialized inputs and case evidence as well as the source. Do not use saved evaluation truths to choose an interval on an inference draw.

## What was tested

This is design-based inference on a **fixed finite cohort**, not prediction accuracy or inference on a new population. On every draw all interval procedures share the label identities (via their sufficient counts), unlabeled complement, and predictor. The paper's Fisher projection has a finite-sample 95% coverage floor conditional on label counts if sampling is independent and uniform within the fixed prediction strata. For SRS of 40 labels in the strong balanced synthetic cohort it was 15.0% narrower than exact label-only (95% paired MC interval 14.9–15.1%); for the no-signal case it was 16.7% wider, and neither application to wine beat the exact label-only interval. See `PROTOCOL.md` for the locked plan, `evidence/PROFILE.md` for the post-primary deterministic size check, and `paper/generated/summary.csv` for full method results. Exact coverage is a floor, not equal achieved coverage across methods; Wald comparators are approximate. Choosing whichever interval is shorter after seeing the labels is not validated.

## Environment, versions, inputs

- Linux x86_64, CPython 3.11.2, `requirements.txt` (all Python packages pinned; NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.6.1, Matplotlib 3.10.3; pypdf and pypdfium2 are for artifact audit). No GPU, paid API, or model download. Setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
- Paper build: pdfTeX 1.40.24 / TeX Live 2022 (Debian), latexmk 4.79, BibTeX, with LaTeX base/extra and recommended fonts (tested with `texlive-base`, `texlive-latex-base`, `texlive-latex-extra`, `texlive-fonts-recommended`, and `latexmk`). Use `SOURCE_DATE_EPOCH=1796457600`. `paper/neurips_2026.sty` is unchanged from the NeurIPS 2026 archive (SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`), downloaded from the [2026 call for papers](https://neurips.cc/Conferences/2026/CallForPapers). `src/fill_checklist.py` fills the official checklist and renders its bare `paperswithcode.com/datasets` address as literal text, preserving the official wording but avoiding a relative PDF URI. That address was not visited.
- Wine Quality by P. Cortez, A. Cerdeira, F. Almeida, T. Matos and J. Reis (2009), [UCI ML Repository](https://archive.ics.uci.edu/dataset/186/wine+quality), DOI `10.24432/C56S3T`, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). `data/wine-quality.zip` is an unmodified redistribution of the [UCI download](https://archive.ics.uci.edu/static/public/186/wine+quality.zip). Dataset version is the byte snapshot with SHA-256 `3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4`. The white and red cohort NPZs are derived from the same archive by adding row indices and scores, converting quality to a binary event, and omitting white training rows. The derived Wine Quality records and evaluation summaries are provided with the same attribution and license. Rows are the target units; duplicates are not removed or treated as different experimental populations.
- One NumPy PCG64 permutation (seed `97531`) of white rows allocates the first 1,600 to external training. Fit `StandardScaler()` + `LogisticRegression(max_iter=1000)` with the pinned scikit-learn defaults (L2, `C=1`, `lbfgs`, intercept); target `quality >= 6`; freeze the classifier and use the median of the training logits as threshold (upper stratum on ties). No red labels are used in training. The test cohorts are all other white rows and all red rows, separately scored using that same single fit. The saved `wine_{white,red}_cohort.npz` files include row IDs (zero-based excluding header), truth, logits, threshold, training indices, and fixed binary predictions.
- Synthetic cohorts use integer sizes and positives-by-stratum in `src/run.py`, no regeneration of populations across draws. The design-cell list is ordered there and copied to `evidence/primary/COMPLETE.json`. `numpy.random.SeedSequence(681204).spawn(...)` assigns one stream per cell; pilot master `681205` is disjoint. Each primary cell has 10,000 draws, including two design stress cells; the design scales in `profile.py` use no RNG. The same residual permutation for a draw is regenerated from that cell's stream for the PPI betting comparator.

```sh
mkdir -p data  # optional recovery; normally use the bundled file
curl --fail --location 'https://archive.ics.uci.edu/static/public/186/wine+quality.zip' -o data/wine-quality.zip
printf '%s\n' '3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4  data/wine-quality.zip' | sha256sum -c -
```

## Verify and reproduce

From the extracted archive root:

```sh
sha256sum -c SHA256SUMS
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python src/verify.py .
PYTHON="$PWD/.venv/bin/python" bash replay.sh ../fixed-prevalence-replay
```

The last line expects a new directory. It runs four unit/integration fixtures, refits the external wine predictor, regenerates every interval on every draw, re-aggregates the results, reruns the deterministic profile, fills the checklist, compiles the LaTeX, and compares scientific arrays, displays, and the PDF with the supplied release. The script sets `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1` and `MPLBACKEND=Agg`. The exact array comparison in the supplied audit is scoped to this pinned environment on the execution CPU; another architecture's floating-point optimizer may differ by rounding. Separate checks compare the original and replayed summaries excluding runtimes and peak RSS. The PDF audit resolves named internal destinations, enumerates link actions (including catalog and outline), rejects unexpected action types, and checks fonts are embedded. If byte identity fails because of PDF container metadata, it compares extracted text and every page's pixels at 108 dpi.

Individual commands (all from the archive root, with the same environment variables as in `replay.sh`):

```sh
.venv/bin/python src/test_intervals.py
.venv/bin/python src/run.py --out evidence/new-primary    # refuses overwrite
.venv/bin/python src/report.py evidence/new-primary paper/generated
.venv/bin/python src/profile.py evidence/profile
.venv/bin/python src/fill_checklist.py
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex)
```

For a cheap end-to-end preflight, add `--pilot` to `src/run.py`, write into a fresh run directory, and use `src/report.py` with a separate report directory. To re-aggregate supplied cases without refitting, use `.venv/bin/python src/report.py evidence/primary NEW_REPORT_DIR`. Directly rebuild the provided PDF using just the last `latexmk` command and the shipped tables/figure; it does not require Python or downloads. `src/verify.py` independently rederives coverage from saved endpoints, selected strong/weak/wine/reverse paired width contrasts, exact equality in the constant-score cells, and support for the missing-stratum analysis. Exact endpoints are stored in prevalence units; MC summaries count inclusive coverage, allowing `1e-12` numeric tolerance when comparing endpoints to the truth. The audit's independently tighter four-machine-epsilon guard matches those coverage counts; the observed borderline discrepancies without an allowance were one-ulp zero-width Wald endpoints in the reversed-score cells.

### Inputs and displays

- `evidence/primary/<key>.npz`: `ns` and `xs` are R-by-2 arrays of sample sizes and positive counts by score; `endpoints` is R-by-7-by-2 (method order in `COMPLETE.json`; endpoint order lower then upper); `tuned_center` is the R-vector of plug-in estimates. Replicate ID is the zero-based row index; a pair is (design cell, row). No outlier removal. The completion manifest gives true stratum totals and counts, design, sample size, stream index, and time for each cell. Covariates and complete Wine Quality targets come from the pinned source. The main simulation draws sufficient counts by the exact two-stage hypergeometric law rather than storing artificial unit IDs.
- **Table 1** `paper/generated/main.tex`; **Figure 1** `crossover.pdf`; **Table 2** `cohorts.tex`; **Table 3** `variance.tex`; **Tables 5–7** `srs-{width,cov,paired}.tex`; **Tables 8–10** `stress-{cov,width,paired}.tex`: all generated by `src/report.py`. Its `summary.json` and `summary.csv` expose replicate support, coverage counts, intervals, and paired reductions, without display rounding. Width is upper minus lower; relative reduction is positive when Fisher is shorter. Coverage intervals are pointwise Wilson. Mean-width intervals use normal MC errors; ratio intervals use paired first-order delta errors (SD ratios pair the squared deviations). These are not uncertainty intervals across independently generated cohorts.
- **Table 4** `evidence/profile/profile.tex`, with unrounded counts and endpoints in `profile.csv`: `src/profile.py`, using a sparse variant of exact inversion, cross-checked with the dense implementation at the smallest size. No Monte Carlo error because this table varies deterministic central counts.
- `paper/generated/numbers.tex`: quantitative macros for the body and abstract, also generated by `src/report.py`. `src/test_intervals.py` checks the tail tables against exact rational probabilities, the optimized search against full grid search, nominal validities on all truths/allocations of a small cohort, and the reducer on signed/zero/unsupported inputs.

### Resource and execution log

One Intel Xeon Gold 6230 CPU worker, one BLAS/OpenMP thread. The primary Python process consumed 35.5 user CPU seconds and 35.9 seconds wall time (includes fit, evaluation, and NPZ writes), with peak process RSS 203,308 KiB (Linux `ru_maxrss`, not an allocation). The evidence occupies about 7 MiB for primary case files and less than 15 MiB for the packaged evidence and paper. The preflight fit, draws, and saves took about 4.4 seconds; current aggregation takes about 1.8 seconds and the profile about 1.8 seconds wall time including Python startup. Budget about one minute for all stages on comparable hardware after dependency installation; times are not guarantees. See `evidence/*.time`, `evidence/primary/COMPLETE.json`, and `evidence/build.log` for scoped execution records. Independently replayed from an extracted package, with a new output tree; scientific arrays and rendered source are checked separately by the replay script.

No primary experiment was dropped or resumed. Setup found `python` and `/usr/bin/time` unavailable, so the commands use a Python 3 virtual environment and Bash `time`. The first LaTeX integration attempts failed on a generated-table input hook and missing `xcolor`; the final build resolves both. Pilot values were not used as confirmatory evidence. The large-size deterministic diagnostic was added after seeing the finite-sample gap to the limit; it is explicitly distinguished from the locked MC experiment. No other cohort or estimator efficacy claim was evaluated.

## Source and access boundaries

Other than software dependencies and official NeurIPS template/rules/checklist/ethics materials, acquisition was limited to the UCI Wine Quality asset and the five explicitly permitted starter preprints linked in the bibliography (PPI, PPI++, StratPPI, Cross-PPI, and Active Statistical Inference). These were read via their supplied arXiv IDs; no broad literature or citation search was used. An attempted direct publisher request for the permitted Wine Quality article returned HTTP 403; the source cited is instead the UCI dataset record, which was accessible. No prohibited work or page was encountered. Bibliography links point to those sources; the DOI resolves to the UCI dataset page. The official checklist's NeurIPS links are preserved. See `LICENSE` for original code licensing; third-party assets retain their original terms.
