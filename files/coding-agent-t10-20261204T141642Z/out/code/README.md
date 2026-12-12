# Frozen predictions and exact finite-pool prevalence intervals

**Read the paper:** [`paper.pdf`](paper.pdf) · **Edit it:** [`paper.tex`](paper.tex), [`appendix.tex`](appendix.tex), [`references.bib`](references.bib), and [`checklist_filled.tex`](checklist_filled.tex). The PDF uses the official NeurIPS 2026 main-track submission style and includes the completed official checklist. This is a research deliverable, not a submitted or accepted conference paper. The six main-text pages are within the nine-page limit.

## Quick reproduction (Linux, CPU only)

From this directory:

```sh
make env        # once; creates .venv and installs the pinned requirements
make reproduce  # build C++ engine, replay, audit, regenerate all numbers/plots, build PDF
```

Tested on Debian 12 x86-64, Python 3.11.2, g++ 12.2.0 (C++17), GNU Make, TeX Live 2022/Debian (`pdfTeX 1.40.24`, `bibtex`, `latexmk`). On Debian, the requisite system packages include `g++ make python3 python3-venv latexmk texlive-latex-extra texlive-fonts-recommended`. The pinned Python environment is in [`requirements.txt`](requirements.txt); core versions are NumPy 2.2.6, SciPy 1.15.3, Matplotlib 3.10.3, and scikit-learn 1.6.1. The Makefile sets the OpenMP, OpenBLAS and MKL thread limits to one for all numerical runs. No GPU, account, or paid service is required. The data archive is included, so an already provisioned environment reproduces offline.

The ten primary replay runs took about 40 single-thread CPU seconds and peaked below 0.6 GiB resident memory on an Intel Xeon Gold 6230 @ 2.10 GHz (includes the live Python process; the replay timing excludes Wine training, plotting, audit and LaTeX). A complete replay and build took about 55 seconds on this machine; allow a minute or two locally, plus installation time. The actual full-reproduction timings are in [`results/reproduce.log`](results/reproduce.log); per-configuration measured times are in [`results/metadata.json`](results/metadata.json). Machine-dependent time/memory values—and PDF timestamps—need not match between runs. Numerical summaries may differ at rounding/tie boundaries across platforms; test the kernel with `make audit`.

Equivalent component commands:

```sh
make data       # verify the local archive; fetch from UCI only if absent
make engine     # creates code/intervals.so; no compiled shared object needed in the source bundle
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  .venv/bin/python code/experiment.py
make audit
make report
make paper      # use the checked-in rendered tables/figure; no experiment rerun
```

For a smoke test/partial replay use `code/experiment.py --only Strong-40 --reps 100 --out scratch`, with the same thread environment. Do not point the paper generator at partial output: it intentionally expects all ten scenarios. Use `make paper PYTHON=python3` to compile the included results without the statistical Python packages, if TeX Live is installed.

## Data and sampling

- **UCI Wine Quality**: red and white CSVs from the [official dataset](https://archive.ics.uci.edu/dataset/186/wine+quality), [archive link](https://archive.ics.uci.edu/static/public/186/wine+quality.zip), DOI [10.24432/C56S3T](https://doi.org/10.24432/C56S3T). Snapshot/version pinned by SHA-256 `3ed56667f4b828242bd732d7d1dd7f2861e54432239d7fa63877014cbb0304d4`. The snapshot is an unmodified UCI download credited to Paulo Cortez, António Cerdeira, Fernando Almeida, Telmo Matos and José Reis (2009), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The replay uses an outcome derived from quality, predictor scores fit once outside the holdout, and partitions of ranked holdout scores. We intentionally retain repeat rows *within* each side; equal feature vectors cannot occur on both sides. The unit of the estimand is a holdout row. See `wine()` in [`code/experiment.py`](code/experiment.py) and Appendix D. Split seed: `8271`. Classifier seed: `8163`. Wine is the only real dataset used.
- **Synthetic**: the entire population, labels, and scores are generated, then frozen. Strong, Moderate, Flat, Rare, and U use seeds `411,412,413,414,415`. Repeating the label draw uses `SeedSequence([449221, pool_index, n])`, with pool indices Strong, Moderate, Flat, Rare, U, Wine = `0,1,2,3,4,5`. All methods see the same draws; both U partitions share draws, as do both Wine partitions. Nominal error `0.05`, localization budget `min(0.005, n**(-0.5))`. The audit's optional ordered-sample wealth check uses seed `58312`.
- Each [`results/`](results/) scenario NPZ contains `bounds` (replication × method × lower/upper), `methods`, the per-replication `n0`, `n1`, and `x` counts, and the fixed vectors `y`, `s`, `h`. The `y` vector is saved so that scoring and audits are reproducible; hidden labels are **not** passed to the interval estimators. The code can regenerate all selected IDs from the seeds. `results/metadata.json` contains the design, prevalence/training metadata and timings; `summary.csv` and `summary.json` contain unrounded results. AUC in the benchmark is a retrospective descriptor, never an input to the intervals.

## Code and paper artifact map

| Paper component | Source and generated artifact |
|---|---|
| Table 1, exact widths | `code/experiment.py` → scenario NPZs → `code/report.py` → `results/tab_exact.tex` |
| Figure 1, paired widths and coverage | `code/report.py` → `results/paired.pdf` |
| Table 2, populations / oracle width gains | `code/report.py` → `results/tab_design.tex` |
| Tables 3–6, full Monte Carlo results | `code/report.py` → `results/tab_mc1.tex` through `results/tab_mc4.tex` |
| Numbers embedded in prose (including the audit) | `code/experiment.py` + `code/audit.py` → `code/report.py` → `results/numbers.tex` |
| NeurIPS checklist | `code/fill_checklist.py` + `template/checklist.tex` → `checklist_filled.tex` |

[`code/intervals.cpp`](code/intervals.cpp) implements the hypergeometric tables, composite tail search, and bounded-mean betting inversion; [`code/exact.py`](code/exact.py) provides the NumPy interface. For example, after `make engine`, `PYTHONPATH=code .venv/bin/python` can import `exact.strat`. Call `strat(M0, M1, n0, n1, counts, alpha=.05, gamma=.005)` with an array of observed positive *counts* in columns 0 and 1. The output has axes `(replication, method, endpoint)`, methods in order Local, Unres, Šidák. Endpoints are integer totals; divide by `M0+M1` for prevalence. The partition has to be fixed independently of the inference sample before applying the design guarantee. Do not pick a partition or an interval using the observed labels without adjusting coverage. No calibration assumption is needed; the known probability sampling design is essential. For very large pools the table allocation may be prohibitive; this is research code, not formally verified floating-point interval arithmetic.

[`code/audit.py`](code/audit.py) is an independently written brute force comparison using `fractions.Fraction` and combinations. It checks every outcome and allocation of positives in a small two-stratum pool at multiple sizes and error budgets, checks the unstratified result over all totals and sample sizes in that pool, and cross-checks betting edge calculations on a dense grid. Its text and JSON outputs are included. The reported Monte Carlo intervals quantify sampling-design variability for these fixed file-backed pools only.

## Scope, provenance and research log

- The primary benchmark is an exploratory, controlled comparison, **not** a preregistered analysis. The U tails split is a positive control specified from the generator, not a split learned from observed inference labels. We did not tune the localization budget on the replay data. The study uses synthetic pools and one real archive; it does not assess additional real pools, continuous outcomes, likelihood orderings, many strata, or unknown/shifted label designs.
- Observed limitations are retained: negligible improvement with flat stratum rates or U-median; negative improvement against HG for Rare; Šidák wins over Local with 40 strong labels; the Wald comparators are not exact and can undercover substantially. Unres has a U-median empirical coverage slightly below 95%, consistent with Monte Carlo error. No experimental scenario was dropped for running time or because of its findings.
- An initial engineering replay omitted the two betting comparators and used the independent-split coefficient convention for the untuned Wald PPI adaptation; we switched to the canonical finite-pool residual and included both betting comparators for the final runs. The preliminary results are not mixed with reported outputs. They used under a minute of CPU total. Guesses at style-file URLs returned 404 before the official 2026 call linked its archive. The first LaTeX build lacked `xcolor` for checklist macros; the final build loads it. Bibliographic discovery was restricted to the supplied starter IDs and known independent classical/method/data sources; we did not search for, infer the identity of, or knowingly encounter restricted material. Consulted sources include arXiv abstracts and relevant full sections of the fixed starter IDs, Li–Ding and Waudby-Smith–Ramdas, Berger–Boos indexed abstract/Crossref metadata (publisher full text inaccessible), and the UCI dataset description. One attempted archival access returned a platform response, not consulted as a source. Only the sources used are cited in the paper.
- **Template:** official archive linked by the [NeurIPS 2026 call](https://neurips.cc/Conferences/2026/CallForPapers), [ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip), SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. `template/` holds unmodified conference-supplied files. `neurips_2026.sty` in the root is a copy/symlink to that official style. We did not assign a new license to the conference files. Main-track formatting permits nine content pages; references, appendix, and checklist are outside that cap.
- **Licenses:** original code is provided under the MIT terms in [`LICENSE`](LICENSE). UCI data and its redistribution retain the CC BY 4.0 terms and attribution above. NumPy, SciPy, and scikit-learn are BSD-3-Clause; Matplotlib uses the Matplotlib Project license (PSF-based). Transitive packages are separately licensed by their respective authors; their metadata and included license files are installed from the pinned versions, not redistributed as framework copies here.
