# Auditing Small-Budget LLM Benchmarks — reproduction bundle

Start in the bundle root (the directory containing `run.py`). Paper: [`paper/main.pdf`](paper/main.pdf), LaTeX entry point: [`paper/main.tex`](paper/main.tex). This is an anonymous NeurIPS 2026 main-track-format proof, not a submission or acceptance. It includes the official paper checklist. The author-use disclosure describes the autonomous research agent's role.

## Requirements and inputs

- Tested on Linux x86-64, CPython 3.11.2, four CPU workers (each limited to one numerical-library thread during fitting), no GPU. `requirements.txt` pins every Python dependency, including NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.6.1, joblib 1.5.1 and Matplotlib 3.10.3. `uv` was tested at 0.13.5. For compiling, tested with pdfTeX 1.40.24 (TeX Live 2022/Debian), BibTeX, and latexmk 4.79; install standard LaTeX and recommended fonts (e.g. Debian `latexmk texlive-latex-extra texlive-fonts-recommended`). The official style is vendored unchanged. Template source: [NeurIPS 2026 CFP](https://neurips.cc/Conferences/2026/CallForPapers), [official zip](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) (SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`). Main text, figures, and tables span six pages before the separately paginated references, appendix, and checklist; main-track limit is nine.
- The 13 score matrices and seven aligned OpenLLM ID sidecars come from [benchmark-prediction](https://github.com/socialfoundations/benchmark-prediction/tree/55faff496947789f94e6b5908c77cbc3e84f81ad/data/scores) (Zhang, Dorner & Hardt, NeurIPS 2025), commit `55faff496947789f94e6b5908c77cbc3e84f81ad`. `fetch.py` downloads those files, needs no credentials, and validates `data.sha256` before the experiment loads them. Do **not** use arbitrary joblib/pickle files. Alternatively put the exact files under `upstream/data/scores/` from a pinned clone, then run `fetch.py --check`. The scores are from the public package (MIT, `UPSTREAM-LICENSE.txt`), assembled from Open LLM Leaderboard and HELM-Lite; no extra claim is made about rights to the upstream question text, gated records or weights. We do not redistribute those materials. The new analysis code is MIT (`LICENSE.txt`); the NeurIPS style retains its upstream terms.
- All archived columns remain, in original index order. OpenLLM duplicate model names are reduced to the first occurrence after verifying identical responses; distinct names are kept. Group IDs use case-folded namespace before `/`, with a common bucket for unqualified names. HELM models have positional IDs (not assumed aligned across datasets). The separate nonzero sensitivity excludes all-zero OpenLLM Math rows before splitting. The observed response matrix, not an independently normalized leaderboard score, is the target.

## End-to-end replay (new fits, then scores, summaries and proof)

The shipped reference outputs are under `results/`. This workflow writes to a separate `replay/` directory so it does not overwrite the evidence or the measured historical timings. On the tested system allow about 2 minutes for fitting plus reduction, plus dependency installation, downloading roughly 75 MB of pinned inputs, and the TeX build. Slower hosts will need longer. The recorded worker and reducer memory measurements are not simultaneous totals; a four-CPU machine with 4 GiB RAM and about 1 GiB scratch is a conservative starting configuration, not a tested minimum.

```sh
uv venv --python 3.11 .venv
uv pip sync --python .venv/bin/python requirements.txt
# Alternative: python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
set -e
P=.venv/bin/python
$P fetch.py
$P tests.py
mkdir -p replay/results replay/paper
$P run.py --dev --out replay/results/dev --workers 2 > replay/results/dev-run.jsonl
$P summarize.py --dev --raw replay/results/dev --out replay/results/dev-summary
$P run.py --out replay/results/raw --workers 4 > replay/results/run.jsonl
$P summarize.py --raw replay/results/raw --out replay/results/summary > replay/results/summary-run.jsonl
$P diagnose.py --raw replay/results/raw --out replay/results/summary/diagnostic.csv
$P exhibits.py --summary replay/results/summary --out replay/paper/generated --logs replay/results
cp paper/main.tex paper/references.bib paper/neurips_2026.sty paper/checklist.tex replay/paper/
(cd replay/paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)
$P verify.py --replay replay
```

`run.py --resume` can fill missing shards in an *unchanged* output configuration (do not reuse shards after changing inputs/settings). Use a fresh output path when experimenting. `--workers 1` reduces fitting concurrency. Each prediction sees only source rows and the target's queried responses; the full test scores support retrospective scoring/variance checks. The single-panel replication index is not the query budget. Random seed root 903729; NumPy seed keys are dataset, protocol, fold, channel and budget, with the exact ordering in `run.py`. Bootstrap seeds are 818373 (namespace) and 818372 (model ID). Five disjoint group/row folds per protocol, 64 panel draws per randomized method per fold, 10,000 model-composition bootstrap draws. Settings and the pre-held-out decision rule are in [`notes/design.md`](notes/design.md).

To rebuild the paper *from shipped summaries* without fetching data or refitting, run `.venv/bin/python exhibits.py` and `(cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex)`. To regenerate the summaries except the post hoc diagnostic from saved observations, use `.venv/bin/python summarize.py --out /tmp/audit-summary`; `diagnose.py` additionally needs the pinned matrices. `verify.py` on the shipped bundle independently recalculates all primary paired contrasts and intervals from saved row-level records and checks proof length, embedded fonts, and PDF annotation actions. Full replay comparison uses exact keys, selections, and integer/string arrays, absolute tolerance `1e-10` on floating raw arrays and `1e-9` on summary floats, and exact printed table fragments. Runtime/RSS footnotes are excluded from numerical equality; a clean rebuild need not have the same PDF bytes.

## Evidence and exhibit map

- `results/raw/{protocol}-{dataset}-{fold}.npz`: positional row and column IDs begin at zero. `target_rows`, `ids`, `groups`, `truth` and `train_rows` identify supports. `methods_{k}` labels the second dimension of `pred_{k}` (draw × method × target). Values are fractions; deterministic methods' predictions repeat over the draw dimension. `uniform` stores shared nested random panels for `srs`, `random_ridge`, and `aipw`; `anchor_panel_{k}` and `anchor_weights_{k}` are response anchors, shared with `irt`; `greedy_panel` is the nested greedy list. `panel_*` includes the core first then audit items for randomized stratified methods, shared by `core_survey` and `audited`. `var_*` arrays are exact per-target design variances in squared fractions (scoring-only, not actual queries). Supports, no train/test overlap and exactly `k` distinct queries are asserted during reduction. `results/dev/` is a development slice from outer-training rows only, not an additional test set.
- `summarize.py` produces `dataset.csv` and `macro.csv` (row/draw loss metrics and within-fold ranks), `support.csv` (input/retained dimensions and score filters), `primary.csv` (method minus reference, pp), `rank_mc.csv` (within-fold rank contrast MC SEs), and `variance.csv` (per-benchmark design MSE in pp², alongside replay MSE). `diagnose.py` adds `diagnostic.csv`: exploratory exact bit-profile overlap and average shared-panel pair variance within close and wide gap strata. Benchmark rows are paired in primary comparisons; the resampling units are the global namespaces or model IDs, not the number of archived rows or pairs. The finite archive and fitted instruments are held fixed in the uncertainty analysis.

All displays are produced by `exhibits.py` using the exact keys below (normal rounding of full-precision summaries):

| Paper exhibit | Output in `paper/generated/` | Source and filter |
|:--|:--|:--|
| Table 1: methods | `main.tex` | `macro.csv`, `org`, budget 32, nine main methods; pair support from `dataset.csv` |
| Table 2: primary contrasts | `contrasts.tex` | `primary.csv`, `org`, budget 32, three pre-specified references and both resampling units |
| Fig. 1: error and variance | `tradeoff.pdf` | left: `macro.csv`, `org` budgets 16/32/64; right: `variance.csv`, `org` budget 32, per-benchmark ratios against `strat` |
| Table 3: support | `support.tex` | `support.csv`, `org` and `helm` |
| Table 4: per benchmark | `per_benchmark.tex` | `dataset.csv`, `org` and `helm`, budget 32 |
| Table 5: sensitivity | `sensitivity.tex` | `macro.csv`, protocols `org`, `row`, `helm`, `nonzero`, all budgets |
| Table 6: core shares | `fraction.tex` | `macro.csv` and `variance.csv`, `org` budget 32, share variants and endpoints |
| Numeric claims in text | `numbers.tex` | exact per-method, cohort, and diagnostic keys enumerated in `exhibits.py`; timings from JSONL logs |

## Run and independence notes

- Two source-only development shards (including the largest matrix) completed before the final batch. The development panel SEs gave a rough check on the 64-draw plan for the macro MAE; they do not estimate transfer uncertainty. No accuracy-driven tuning on held-out folds. Five mechanical unit checks passed, including exact small-population enumeration of unbiasedness/variance (a unit test, not an experimental result).
- `results/run.jsonl`: 105 final shards, 49.0 s elapsed, 191.1 aggregate worker process CPU seconds, largest single-worker high-water mark 265 MiB. `results/summary-run.jsonl`: reduction 55.5 s elapsed, 55.4 CPU seconds, peak process RSS 370 MiB. `results/dev-run.jsonl` and `results/dev-summary.jsonl` are separate. Timings are from the Intel Xeon Gold 6230 host, with a four-CPU cgroup quota and 16 GiB memory cap; these limits are not memory measurements. Pilot, final fit, and reduction completed without failed fit shards. The paper-defined AIPW was selected rather than invoking the upstream package directly; `tests.py` checks it against an explicit sklearn implementation. A first exhibit build failed (a TeX-string escape in the script); the first PDF compile failed before adding the official checklist's color package. These were corrected without changing experiment observations. Agent time, dependency setup, data acquisition, auxiliary diagnostics, and publication formatting were not exhaustively metered. No gp-IRT reproduction, adaptive policy run, live model inference, or temporal benchmark split is claimed.
- The literature consulted was drawn only from the explicitly permitted starting list, and template/ethics and pinned data pages were used for their designated purposes. No search for the restricted paper was made and no prohibited material was known to have been encountered. The citations in `paper/references.bib` were checked against the allowed papers. The initial unavailable web-search call queried the official conference format, not related research; the format was obtained via the official CFP and handbook.
- Release verification details: see `results/delivery-check.txt`. Use `sha256sum -c SHA256SUMS` from the bundle root to validate the supplied payloads.
