# Reliability at a Fixed Budget: Auditing Permutation SHAP Against Exact Attributions

**Paper:** [`paper/paper.pdf`](paper/paper.pdf) · **LaTeX entry point:** [`paper/paper.tex`](paper/paper.tex) · **Locked protocol:** [`provenance/protocol.md`](provenance/protocol.md)

This is a CPU audit of one-shot, probability-scale permutation SHAP for a *fixed* finite background and a *fixed* trained model. Three public tabular benchmarks, two classifiers, and four path budgets are audited against exact Shapley references. The reference is exact for the declared game, not a causal or policy ground truth. Do not use these models or audit thresholds to make credit or medical decisions.

## Quick verification (no data download or training)

In the main working directory or the extracted archive:

```sh
# Tested with CPython 3.11.2 on Linux x86_64.
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
# In the extracted archive only:
sha256sum -c MANIFEST.sha256

make test                  # independently known games, model references, and scorer edge cases
make verify                # re-derive main counts and interval contrasts; audit integrated PDF
make summary displays      # rebuild all estimates and visuals from saved raw cases
make paper                 # rebuild the PDF with the official style
```

`requirements.txt` is the installed dependency lock (including NumPy 2.2.6, SciPy 1.15.3, pandas 2.2.3, scikit-learn 1.6.1, folktables 0.0.12, Matplotlib 3.10.3, and PDF check dependencies). The PDF was built with TeX Live 2022/Debian, pdfTeX 1.40.24 and latexmk 4.79; the standard LaTeX base, recommended fonts and `amsmath`, `booktabs`, `graphicx`, `hyperref` etc. are needed. ICML 2026's original style, bibliography style and supplied `fancyhdr.sty` are bundled; there is no main-track paper-checklist form in the consulted ICML 2026 instructions. The required Impact Statement and a supplementary reproducibility checklist are both in the PDF. The main body ends by page 5 of the eight permitted; references and appendices follow. PDF binary metadata can vary on rebuild. The code does not need a GPU, model checkpoint download or paid service.

## Obtain the three official data versions

`make acquire` downloads the pinned files only if absent, verifies SHA-256, and prints the loaded sample sizes. `DOWNLOAD=...` can set another location. Official sources rather than redistributing the raw inputs are used in the portable archive; the original `/work/data/raw/` has the verified inputs from the run. A new empty-directory download was independently tested (see `provenance/download_replay.log`). If a data host changes the file, the program aborts rather than silently accepting a new version. You can copy the original files into `data/raw/` with the exact names below and reverify. No network is used for fitting after acquisition.

| Saved file | Source, version and processing | SHA-256 |
|---|---|---|
| `german.zip` | [Official UCI archive](https://archive.ics.uci.edu/static/public/144/statlog+german+credit+data.zip), dataset 144 ([DOI](https://doi.org/10.24432/C5NC77)), `german.data` original 20 fields, good credit = class 1. UCI lists CC BY 4.0; credit Hans Hofmann and UCI. | `e12d9d5def6845c0622634a1cd2ab87fa470668c4298f1ec52a4e403376a435b` |
| `acs_wy_2024.zip` | [U.S. Census Bureau ACS PUMS Wyoming person records](https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pwy.zip), 2024 1-year, `psam_p56.csv`. ACSIncome eligibility/target as in folktables 0.0.12 (MIT), native `RELSHIPP` codes, raw `PINCP`, no survey weighting or dollar adjustment. The Bureau supplies the original public-use data; this audit is not a Census estimate or conclusion. See the [Bureau's citation policy](https://www.census.gov/about/policies/citation.html) and archive ReadMe. | `abaa0963ea732336b84546ba7efb4a922e37c89ca8d04a35a673f7865b589132` |
| `pima.arff` | [OpenML id 37 v1 ARFF](https://api.openml.org/data/v1/download/37), `diabetes`, [catalog](https://www.openml.org/d/37) license field `Public`. Original numeric zeroes are unchanged; positive label `tested_positive`. Credit the original NIDDK dataset and archive providers. | `4eddd5b2b64679e8888348e306520a393d6a28e1ddc9643cfb76fc5d912d6d40` |

## Recreate estimates from scratch

Use fresh paths for any run (existing nonempty paths are rejected):

```sh
make acquire
make test
make pilot    # optional, distinct four holdout cases and four trials per cell

time make run RUN=results/reproduction
time make summary RUN=results/reproduction SUMMARY=results/reproduction_summary
.venv/bin/python src/render.py results/reproduction_summary/summary.json paper/generated
make paper
make verify RUN=results/reproduction SUMMARY=results/reproduction_summary

# Inexpensive one-full-cell replay, plus independent exact reference check:
.venv/bin/python src/run.py --data pima --models logistic --output results/new_pima_replay
.venv/bin/python src/verify_results.py --exact --replay results/new_pima_replay
```

On the logged Intel Xeon Gold 6230 host, the full sequential primary fit/audit took about 6 min wall with one worker and one prediction thread (~350 s process CPU); the completed pilot took ~12 s, the Pima one-cell replay ~3 s, and the reducer and renderer ~2 s each. Actual times and inclusions are in `provenance/*.log`, `results/confirm/*.{json,npz}` and Appendix B. Let several minutes more for installs, download and PDF tools. These are measured examples, not limits; no scheduler allocation/peak-memory proxy is reported. Primary raw and metadata storage is about 27 MiB. Full reproduction regenerates new timings, which are expected to differ. For the original paper numbers, rebuild from the supplied original `results/confirm`.

### Seeds, keys, and artifact layout

- `src/datasets.py`: acquisition, all original field names and numeric/categorical schema, fixed fit definitions, and split logic. Base seed `41037`; data indices German/ACS/Pima=`0/1/2`. Split and forest fit seed `41037 + data_index`. Holdout audit shuffled by `[41037, d, 1]`, uniform training background sampled by `[41037, d, 2]`. First four held-out permutation entries are the disjoint pilot, next 96 the primary sample. The same per-data split, background and rows are used for both models.
- `src/game.py`: probability predictors evaluated on feature-wise hybrids, IID and paired marginal path tools, exact logistic enumeration, and forest leaf closed form. `src/run.py` is the worker entry point. Path RNG entropy `[41037, d, original_row, stream, trial, 3]`; the reverse and IID methods share forward paths, but their two streams are independently keyed. Paths are nested by budget. Timing uses order seed `[41037,d,model_index,original_row,4]` and separate draw seed `[41037,d,original_row,method_index,budget_index,rep,5]`. Timing selection is the first eight audit rows, three calls per condition.
- `results/confirm/COMPLETE` names the six completed cells. Example `german_forest.npz`: original zero-based `test_ids` and background/train/heldout IDs; `reference` has axes `[case, field]`; `estimate` is `[case, sampler, budget, stream, trial, field]` in probability units (`methods`: `iid,reverse`; `budget`: `2,8,32,128`; `stream`: `0,1`). `base` and `f_x` support efficiency checks; `heldout_y`/`heldout_pred` support model performance. `timing_ms` is `[timed case, sampler, budget, replicate]`. JSON sidecars record checksums, timing and support. Pilot data are in `results/pilot_v2` and are not consumed for main results.
- `src/summarize.py`: uses `53089` and ordered cell index as bootstrap RNG entropy, with 4,000 multinomial case blocks. Writes `results/summary/summary.json` (rates, counts, denominators, CIs, costs, gap strata) and `case_counts.csv` (2,304 cell/row/budget records). Undefined estimates become JSON `null`, not zeros. The diagnostic and paired comparisons use explicit common case keys; no replications masquerade as independent observations.
- `src/verify_results.py`: independent signed-list implementation, count calculations for all cells and budgets, and an independent reconstruction of the bootstrap for two planned contrasts and the gate risk. `--exact` evaluates all relevant direct sklearn coalition vertices for the first German forest audit case (dropping dummy fields separately per background); `--replay` compares a newly fit Pima logistic cell without comparing timings. `src/verify_pdf.py` checks the integrated PDF, including all link action types and display inventory.

### Paper exhibits

All exhibit values and the numeric prose macros come from `src/summarize.py` followed by `src/render.py` (no manual spreadsheet or pasted table values):

| Exhibit | Output from `src/render.py` |
|---|---|
| Fig. 1, one-run budget response | `paper/generated/dose.pdf`, included through `main_displays.tex` |
| Table 1, focal B=8 operating points | `paper/generated/main_displays.tex` |
| Tables 2–3, dataset/fit and charge/latency | `paper/generated/setup_table.tex` |
| Appendix oracle-gap, full one-shot sensitivity, gate, and paired contrasts tables | `paper/generated/appendix_displays.tex` |
| Numeric macros and measured runtime paragraph | `paper/generated/numbers.tex`, `paper/generated/resources.tex` |

See [`provenance/notes.md`](provenance/notes.md) for the failed pilot, sources actually reviewed, audit verification, and template provenance. The original and isolation runs are distinguishable by output path. No all-cell refit from the portable archive is claimed: all cells were independently re-aggregated, German forest exactness was checked for a case by a different method, a separate Pima cell was refit, and the paper was rebuilt.
