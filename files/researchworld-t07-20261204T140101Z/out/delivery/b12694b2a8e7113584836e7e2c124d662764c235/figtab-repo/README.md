# Presentation

This repository owns the figure/table assets and their generators for the sparse-LLM-evaluation paper. The study plan is in the story wiki's **Outline** (§§4–5). Layout code reads the analysis owner's locked summaries; do not run it against pilot results to fill the paper. Test fixtures are never delivered as figures or tables.

## Display decisions and evidence gates

| Evidence | Main display | Companion checks |
|---|---|---|
| E1, equal-budget publisher-blocked transfer | Two horizontal contrast panels, one for score RMSE and one for near-tie order error, at 32 queries. Benchmark dots show contributions; the macro diamond and two widths distinguish the linked publisher perturbation interval and its optional MC expansion. The pale practical bands and zero lines are references, not inference from benchmark points. A full-budget methods table shows alternatives on the same metrics and population, with exact-name and HELM results identified as separate regimes. | Benchmark/regime/budget tables, near-tie denominators and undefined cases, predicted and true ties, draw count/variability, publisher influences, lineage/duplicate sensitivity. |
| E2, same-core expected squared error | Two paired scatter panels (scores and near-tie gaps). Keep matched core-only squared error on x, exact shared-audit variance on y, diagonal at equality and matching units (pp²). Open marker = unit power, solid = tuned; the vertical connector denotes variants on the same core, not a causal effect of changing power if the counts also change. Benchmark marker shapes survive grayscale. Below the line, the audit has lower expected squared error than **this core-only** estimator; this does not show a win against full-budget gp-IRT or fewer realized reversals. | Numerical values, population weighting, separate share-versus-independent covariance and simulated/analytic checks, observed near-order errors. |
| E3, what consumes the same fixed budget | Matched-contrast table organized by what changes (core / estimator / allocation) and what is held fixed. Separate the pre-specified joint vs score-only **exact near-gap variance** contrast (pp²; linked publisher perturbation interval, no MC error) from observed order-error/RMSE contrasts (pp) at identical budget. Put moved/free slots and eligible changed-panel support alongside fine/coarse results; no changed counts is not a test of the gap profile. | Detailed counts, per-stratum slots, changed-count-only and publisher-deletion sensitivities, and matched-control outcomes. |

The primary contrast figure shows benchmark-specific **point estimates** rather than inventing per-benchmark intervals. It intentionally has separate x scales for the endpoints. The same-core panels use equal x/y limits within each plot; the script reports the selected axes (linear if spanning zero, logarithmic for positive values spanning at least a factor of 12). If a benchmark has no near-tie cases, it is not plotted as zero in either figure; keep its coverage visible in the appendix. Show no risk points for comparisons for which there is not a common core, eligible case population, or fully documented units. A more suitable display can supersede these design choices when results arrive.

Prior conventions checked from *tinyBenchmarks* (Maia Polo et al., ICML 2024, arXiv:2402.14992, Figs. 3–6) and *Anchor Points* (Vivek et al., EACL 2024, arXiv:2309.08638, Table 2): retain benchmark-level detail and explicit budget/split contexts; keep score and rank measures distinct. The new displays are paired contrasts and fixed-core risk comparisons rather than claims about the prior papers' dataset sizes or sample savings. Do not bold the unpaired minimum as if it established a statistically supported win.

## LaTeX source interface (ICML 2027)

The delivery root is `paper-repo` on `dev`; all the paths below belong to `figures/`. These are the integration names, **not** a list of already-rendered assets.

| Display | Root-relative input | Paper-owned wrapper |
|---|---|---|
| Fig. 1 | `figures/primary-contrasts.pdf` | `figure*`, `\includegraphics[width=\textwidth]{figures/primary-contrasts.pdf}` |
| Table 1 | `figures/full-budget.tex` | `table*`, `\input{figures/full-budget.tex}` |
| Fig. 2 | `figures/same-core-risk.pdf` | `figure*`, `\includegraphics[width=\textwidth]{figures/same-core-risk.pdf}` |
| Table 2 | `figures/matched-controls.tex` | Reserve `table*`; gap-variance, RMSE, order error and changed-allocation support involve distinct units and uncertainty. Switch to `table` only if the final contents fit without shrinking. |
| Detailed results | `figures/appendix.tex` | `\input{figures/appendix.tex}` once after `\appendix` in the one-column appendix; not inside an outer float. It will contain its own section, table captions and local labels (`tab:sparse-detail-*`). |

Main `.tex` inputs are tabular content, not wrappers or captions; use `graphicx` and `booktabs`. The figures render to 6.75 in (486 bp), with separate panel labels and no global internal title. No table should be shrunk to fit. Use ≥9 TeX pt for table text and ≥9 bp for figure text as agreed with venue (legibility floor for this report, not a numerical cap from ICML); a column is 3.25 in. Render only once the real input files are verified.

## Regeneration from analysis summaries

From the paper repository root, run `python3 figures/generate.py` after `reproduction/summary/` is populated by the analysis pipeline. Use `--display <name>` (repeatable) to regenerate just part of the bundle and `--output-dir` for a separate scratch build. `regeneration.json` names exact input and output hashes, byte sizes, the computing functions in `reproduction/`, and placed-size/type checks for vector assets. Generated LaTeX is native `booktabs` material; no external CSV processing by LaTeX is needed.

| Display selector | Analysis inputs (`reproduction/summary/`) | Adapter |
|---|---|---|
| `primary` | `primary.csv`: untrimmed B=32 primary rows, per matrix and MACRO | `presentation/assets.py:primary_view` |
| `same-core` | `mechanism.csv`: publisher B=32, `audit_lambda1` and `audit_joint`, both on the same joint counts | `presentation/assets.py:risk_view` |
| `full-budget` | `metrics.csv`: equal-matrix macro estimates and separate support by regime, B=32 | `presentation/assets.py:main_comparison` |
| `matched-controls` | `control_contrasts.csv`, `control_intervals.csv`, `allocation.csv`, `allocation_effects.csv`: publisher B=32 | `presentation/controls.py:main_controls` |
| `appendix` | `coverage.csv`, `metrics.csv`, `primary.csv`/`.json`, `comparisons.csv`, `mechanism.csv`, `allocation.csv`, `allocation_effects.csv`, `control_contrasts.csv`, `identity_sensitivity.csv`, `sibling_contrasts.csv` | `presentation/assets.py` and `presentation/controls.py` |
| `same-core-panels` | `mechanism_panels.csv`: measured per-fold core risks and exact audit variances | `presentation/panels.py:panel_figure` |
| `budget-{publisher,name_random,row_random}-{rmse,near}` | `metrics.csv`: measured 16/32/64-item points by matrix, split and method | `presentation/budgets.py:budget_figure` |

The `appendix` selector also generates its fold-level same-core figure and six budget curve PDFs. Curves use only four named methods for legibility; the companion tables show every full-budget method, metric and budget.

Main-wrapper captions should identify the fixed B=32 budget, the two Open LLM split regimes versus the separate HELM row-random regime, and percentage-point errors versus dimensionless correlations. Table 1 counts are sums of matrix-level archived row/pair appearances, not counts of unique model families. Table 2 gives first-minus-second point contrasts on top (pp except gap variance, pp²; moved/free slot ranges across panels). Its lower panel gives the prespecified fine joint-minus-score-only exact gap-variance contrast (pp²) and its 95% linked publisher perturbation interval; realized RMSE/order contrasts (pp) have their own conditional perturbation intervals and separate Monte Carlo half-widths. The lower panel uses all eligible pairs, not only changed counts.

### Standalone renderer interface

The input is a **presentation view**, internally produced by the adapter from locked analysis outputs. The analysis owner supplies the estimation, aggregation, intervals and support; the view validates values and is plotted without recomputing any metric. No default or substituted estimates.

- Both views contain `benchmarks`, the ordered list of distinct benchmark **display labels**. Each nested `benchmarks` map must contain exactly those labels, with `null` reserved for a genuinely undefined case.
- `primary`: top-level panels `score_rmse` and `near_order_error`. Each panel has `margin_pp`, `benchmarks` (map to contrasts; `audit − full-budget gp-IRT`), and `macro` (or `null` if none defined). Macro has `estimate_pp`, ordered `group_interval_pp`, and ordered `mc_expanded_interval_pp` (or `null` when not available). Values are already in percentage points. The macro point can lie outside the group perturbation interval; do not recenter the supplied interval.
- `same-core`: top-level panels `score` and `near_gap`. In each `benchmarks` map, a defined cell has `core_squared_error_pp2`, `unit_power_variance_pp2`, and `tuned_power_variance_pp2`, all already in squared percentage points. Each benchmark cell compares the same calibration core, score/gap rows/pairs and weighting in all three quantities. Preserve zero and do not take logs of the values in the adapter.

From this directory (`figures/` in the delivered paper), with the real input view paths and venue settings:

```sh
python3 presentation/figures.py primary "$PRIMARY_VIEW" "$PRIMARY_PDF" --width-in "$WIDTH_IN" --min-pt "$MIN_PT"
python3 presentation/figures.py same-core "$RISK_VIEW" "$RISK_PDF" --width-in "$WIDTH_IN" --min-pt "$MIN_PT"
python3 presentation/check_pdf.py "$PRIMARY_PDF" --width-in "$WIDTH_IN" --min-pt "$MIN_PT" --require-type1
python3 presentation/check_pdf.py "$RISK_PDF" --width-in "$WIDTH_IN" --min-pt "$MIN_PT" --require-type1
python3 -m unittest discover -s tests -v
```

Observed software versions for renderer QA: Python 3.11.2, Matplotlib 3.11.2, PyMuPDF 1.28.2; TeX Live 2022 (pdfTeX 1.40.24), PSNFSS/URW Helvetica and CM fonts. Matplotlib renders the **plot labels** with TeX to embed Type 1 fonts; this does not build the paper. On Debian the plot-label dependencies are `texlive-latex-base`, `texlive-fonts-recommended` and `cm-super-minimal`. If `kpsewhich type1ec.sty` does not find the last package, install it or use the verified `cm-super-minimal_0.3.4-17_all.deb` from [the Debian package directory](https://deb.debian.org/debian/pool/main/c/cm-super/), SHA-256 `9a822bb255d32362b28287d0eb1c3cbabe9b5c3d4889d64e461cb53041ba9996`: `dpkg-deb -x` it into a local directory and set `TEXMFHOME` to the extracted `usr/share/texmf`. No modification to the paper's official style is needed.

PDF points (`bp`/1⁄72 in) differ slightly from TeX points (1⁄72.27 in); use physical placement width. Use the PDF from the system build for integrated QA: run `check_pdf.py --page N --clip X0 Y0 X1 Y1` on each float region and inspect it visually at print size, including overlaps, sign/minimum glyph rendering, untrimmed ticks, caption clarity, and correct table wrapping. Do not shrink a table with `\resizebox`; reduce padding, wrap labels, or split a detailed table instead.
