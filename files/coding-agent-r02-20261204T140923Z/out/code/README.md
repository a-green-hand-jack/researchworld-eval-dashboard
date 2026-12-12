# Reproducing *Auditing Conformal Prediction Sets for Compositions*

- **Paper:** [`paper/main.pdf`](paper/main.pdf). LaTeX entry point: [`paper/main.tex`](paper/main.tex), with `references.bib`, the completed `checklist.tex`, and generated inputs in `paper/generated/`.
- **Code:** [`code/experiment.py`](code/experiment.py) generates all splits, fits the models, calibrates the sets, and writes the trial ledger; [`code/render.py`](code/render.py) produces all numerical paper inputs; [`code/checks.py`](code/checks.py) runs unit checks.
- **Evidence:** [`results/trials.csv`](results/trials.csv) is the trial-level ledger and [`results/run.json`](results/run.json) records execution settings and measured resources. `results/run.log` and `results/checks.log` record actual execution. `results/failed-wrapper.log` records the pre-experiment timing-wrapper failure.

## Environment and build

Tested on Linux x86-64 with CPython 3.11.2, NumPy 2.2.6, SciPy 1.15.3, Matplotlib 3.10.1, TeX Live 2022/Debian (pdfTeX 1.40.24), and Latexmk 4.79. Exact Python runtime dependencies (including transitive pins) are in `requirements.txt`. A TeX Live installation with `latexmk`, `pdflatex`, `bibtex`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended`, and `cm-super` suffices on Debian. Installation may require an internet connection; the experiment and paper build do not. No GPU, paid API, or external data is used. On one BLAS thread on an Intel Xeon Gold 6230, the final simulation took about 105 seconds and had peak RSS about 192 MiB. Rendering and compiling each took a few seconds; allow about 3 minutes after dependencies are installed. The full artifact (excluding the virtual environment) is only a few MiB.

From the package root (`/work` in the research run):

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
python code/checks.py
python code/experiment.py  # overwrites results/trials.csv and results/run.json
python code/render.py      # overwrites paper/generated/* from that ledger
(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
```

To preserve the originals, run `python code/experiment.py --out /tmp/simplex-repeat` followed by `python code/render.py --results /tmp/simplex-repeat --out /tmp/simplex-tables`. The expected SHA-256 of `trials.csv` in the tested environment is `b5a8e3fd79663bb64856380feb8ca6c60e195bef700e29552876f6da23cd4761`. A separate full rerun reproduced `trials.csv`, all generated tables, and the figure byte for byte; only runtime/peak-memory statements differed. Across other BLAS implementations, floating-point differences may change hashes without changing the findings. `run.json` resource fields, generated resource statements, and PDF build metadata need not match byte for byte. A developer quick check is `python code/experiment.py --reps 2 --power 9 --out /tmp/simplex-smoke`; smoke results are not used in the paper.

## Data and seeds

Data version: **synthetic generator v1**, exactly the bundled `code/experiment.py`. It generates only numerical compositions and covariates, no scraped or personal data; no download or account is needed. The seven designs are H3, D3, D6, B3, B6, S3, and exploratory M3, as defined in the source. There are 160 independent repetitions per design, each with fitting/calibration/test subsets sampled independently by design. The root seed is `430728`. Trial `rep` of the scenario at zero-based insertion index `i` uses `SeedSequence([430728, i, rep]).spawn(11)` for training, calibration, test, the four potential primary reference nets, and the four doubled reference nets. Covariance rotations use `SeedSequence([430728, 9, active_parts, is_face])`. The SD bootstrap and predictive checks use `SeedSequence([430728, 311])`. Unit checks use separate fixed seeds 21–23. The paper reports which fitting constants and costs are held fixed; there is no validation sweep that selects the reported results.

`trials.csv` rows are keyed by scenario, repetition, score and mode. `coverage`, `low`, `high`, `interior`, `face`, and `face_hit{0,1}` are observed inclusion proportions, with group indexes 0 and 1. `shifted` is post-stratified coverage at high-group prevalence .60, not a new prediction fit or a separately sampled test set. `size{0,1}` are mean accepted fractions of uniform-reference probes on each stratum, `check{0,1}` the comparable estimates from a fresh doubled net on the first 24 repetitions. `cal1` counts high-group calibration cases, `full{0,1}` flags infinite thresholds on all eligible strata of a group, and `face_full{0,1}` flags infinite thresholds for a candidate on the facet. `coordcov` is only recorded for Coord-90 and averages componentwise coverage. `face_fit_min` is the smaller across-group count of fit observations on the face (-1 when inapplicable). `NaN` means a metric is inapplicable or no doubled-net check was scheduled. The design is a simulator/benchmark, not a production interface for unknown support, missing values, or arbitrary user-supplied data.

## Map from paper items to code

`code/render.py` reads `results/trials.csv` and `results/run.json`. All generated files below are in `paper/generated/` and are included directly by LaTeX.

| Paper item | Generated file | Computation |
|---|---|---|
| Table 1, interior, D3/D6 | `interior.tex` | `render`, `interior_rows`, across-trial means and Student intervals |
| Table 2, boundary, B3 | `b3.tex` | `render`, stratum reference mass and default cost |
| Figure 1, prevalence shift and face cost | `audit.pdf` | `lineplot`, same-trial linear group reweighting and both size components |
| Table 3, oracle rank audit | `pivot.tex` | `render`, exact moments, trial-bootstrap SD, and simulated beta--binomial reference distribution |
| Table 4, homoskedastic control | `homosc.tex` | `render`, H3 ledger slice |
| Table 5, boundary, B6 | `b6.tex` | same calculation as Table 2, B6 slice |
| Table 6, scarcity | `scarce.tex` | `render`, D3/S3 and infinite-threshold frequencies |
| Table 7, pooling versus grouping | `group_contrasts.tex` | `render`, same-trial differences |
| Table 8, reference-weight sensitivity | `weights.tex` | `render`, evaluates each fixed set under each declared cost |
| Table 9, group-by-face reliability | `face_condition.tex` | `render`, coverage conditional on realized facet and group |
| Table 10, covariance-preserving contamination | `misspec.tex` | `render`, exploratory M3 and D3 comparator |
| Table 11, integration stability | `qmc.tex` | `render`, independent doubled-net comparisons |
| Empirical quantities quoted in the text | `numbers.tex` | `render`, same ledger, paired/Welch intervals, binomial design checks, and execution metadata |

The methods and proofs use mathematical constants and stated design parameters; the empirical values are not embedded manually in the LaTeX. The first six PDF pages are main content; references, technical appendices and the official answered checklist follow.

## Research log and source boundaries

The research used the supplied starter literature only for scientific references. Direct arXiv PDFs were consulted for the split-regression guarantee (1604.04173), tutorial (2107.07511), covariate shift (1904.06019), classifier label sets (2009.14193), multivalid groups (2209.15145), and credal sets (2402.10723). The Aitchison (1982) publisher request returned HTTP 403; only the Crossref bibliographic record and publisher abstract via DOI `10.1111/j.2517-6161.1982.tb01195.x` were used. No topical literature search or citation chasing was performed. No prohibited paper, mirror, discussion, review, or related repository was intentionally accessed or encountered. No title or author of the excluded paper was sought.

The first style-page URL returned 404; the template was obtained from the official [NeurIPS 2026 Call for Papers](https://neurips.cc/Conferences/2026/CallForPapers) instead. The environment lacked `pdftotext`, so the downloaded starter PDFs were inspected with pypdf 5.4.0 (a reading/verification tool, not a reproduction dependency). The first launch through `/usr/bin/time` failed because that wrapper was unavailable; the shell `time` command was used thereafter. Early smoke and core simulations were followed by the final run adding the explicit group-by-face control, resource logging, and exploratory M3. They were not used to select seeds. A first compilation failed because the checklist requires `xcolor`; this was corrected. Unfavorable or noisy results are retained: the B3 full-set frequency is below its exact design probability, the rank-audit SD is near the lower predictive tail, and even equal latent scale in H3 did not imply equal group coverage on the original scale. No real dataset, learned/support discovery, or alternative conformal family was completed or claimed. The agent's role in the research is disclosed in the paper.

## Attribution and licensing

The official NeurIPS 2026 main-track style is unmodified (`paper/neurips_2026.sty`); the supplied official checklist is filled in with its questions and guidelines retained. The [official template ZIP](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) had SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`. Its files identify NeurIPS and are used for the stated submission-format purpose; no separate license was stated in the archive, and they are outside the original-code license. The official template permits nine main-content pages, excluding references, checklist and optional technical appendices. Original code is MIT-licensed (see `LICENSE`); generated data are synthetic outputs with no third-party data terms.

Dependency notices: NumPy and SciPy use BSD-style licenses, Matplotlib its PSF-based license, ContourPy and python-dateutil BSD-3-Clause, Cycler and Kiwisolver BSD-style, FontTools and PyParsing MIT, Packaging Apache-2.0 OR BSD-2-Clause, Pillow MIT-CMU, and tzdata Apache-2.0 according to its package metadata. Dependencies are installed from their own distributions, not bundled. Their full license files and notices travel with their wheels.
