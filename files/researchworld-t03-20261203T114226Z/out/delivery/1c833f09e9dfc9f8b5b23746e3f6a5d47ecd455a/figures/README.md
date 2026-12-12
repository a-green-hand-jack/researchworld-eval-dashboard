# figures/ — delivered artefacts

Written by the generator scripts in `figtab/` (one per artefact, run as `python -m figtab.<script> RESULTS_DIR OUT`), from the
final result files in `analysis/results/` of this repository (the analysis role's delivery, `paper-repo` commit `b18ca2fe7128`; the same files as experiment-repo `02c60d6c0b33`). `sh figures/code/make_all.sh` regenerates every file here; the generators are in `figures/code/figtab/`.
Every PDF records its input files' sha256 and the commit of the result files in its Subject metadata; every `.tex` in its first line. No statistic
is computed here: the CIs, verdicts, fits, crossings and winners are the analysis role's columns (`results/COLUMNS.md`);
this code only draws, counts rows and prints min–max ranges of values in the files.
The paper includes them from `paper/` as `\includegraphics{../figures/<name>.pdf}` and `\input{../figures/<name>.tex}`.

Figures are exactly 5.5 in wide (the generator fails otherwise), text 7–8 pt, vector, no Type 3 fonts: include with
`width=\linewidth` and do not rescale. Tables are bare `tabular`s (wrap in `\footnotesize` and a float; booktabs, no vertical
rules) except the files marked *long*, which are `longtable`s (load `longtable`; they break across pages).

## What each artefact shows and what it covers

"Headline" = random test sample, default budget of each explainer, first N = 100 instances (the one undecided cell was
extended to N = 200 by the sequential rule and prints its N), R = 10 runs per instance, black-box models (MLP, SVM) on 9
datasets. The explainer rows `kernel_dflt` (printed as 'KernelSHAP (default call)': shap default call), `kernel` ('KernelSHAP (plain)': l1_reg=False, 2d+2048) and `perm` ('Permutation sampling') are never pooled. Figure 4's per-case axis abbreviates them to 'KernelSHAP' (plain) and 'Permutation'.

| Artefact (file) | Claim | Shows | Data covered |
|---|---|---|---|
| Fig. 1 `fig1_cellmap.pdf` | C1, C2 | P(agree) at eps = 0.10 with the cluster-bootstrap 95 % CI (verdict-coloured line) and the Wilson interval (grey), per dataset × model, one panel per explainer; 0.95 and 0.80 lines; verdict by marker shape and colour (undecided = hollow grey square); regime tag E / P<k> (k % of budget random) / R. The x axis is zoomed to the data; the chance range of all cells is printed under the panels. | `cells.csv`, `table == headline`, `model_class == blackbox` |
| Table 1 `tab1_counts.tex` | C1 | cells sufficient / undecided / insufficient per explainer at eps 0.05, 0.10, 0.20 and threshold 0.95 | `sweep.csv`, `table == headline`, black-box cells only |
| Table 1 `tab1_cells.tex` (*long*, appendix) | C1, C2 | every headline cell: regime (+ random %), d, N, P(agree) [CI], Wilson lower bound, chance, verdict | as Fig. 1 |
| Fig. 2 `fig2_budget.pdf` | C3 | P(agree) vs budget `m_eff` (log x) with CI bands, per dataset (colour, with d) and model (line style); default budget ringed; chance range printed | `cells.csv`, `table == grid`, black-box; first 40 instances, R = 20 (10 at the top budget); explainers `kernel` and `perm` only (the grid has no `kernel_dflt` rows) |
| Fig. 3 `fig3_margin.pdf` | C3 | P(agree) vs margin, with CI bands, n per bin (where legible) and the margin where the isotonic fit crosses 0.95 with its CI. Top row: random sample (non-enumerated cells pooled per explainer; margin of the 10-run mean, and mean single-run margin). Bottom row: margin-stratified set (screening-run margin; margin of the 10-run mean). Rows are separate sets and never one curve. | `margin_curve.csv`, `margin_crossing.csv` (scopes `pooled`, `stratified_by_screen_margin`, `stratified_by_plugin_margin`) |
| Fig. 4 `fig4_scaling.pdf` | C4 | (a) run-to-run variance relative to ‖mean φ‖² vs random budget (log–log) with a 1/m line through the middle of the points; (b) fitted exponent with 95 % CI per dataset × model × explainer, line at −1, filled = CI contains −1, hollow orange = excludes it; low-d KernelSHAP rows (m approaches all coalitions) are hollow grey diamonds, point only | `scaling.csv`, `x_axis == m_random`, `fit_set == m_ge_2d`; Pima KernelSHAP has no such fit and is absent from (b) |
| Table 2 `tab2a_budget.tex` | C4 | per explainer: grid cells, how many reach 0.95 within the grid, how many at or below the default budget | `budget_needed.csv` (point estimates, N = 40) |
| Table 2 `tab2b_equal.tex` | C4 | one run of m vs the mean of k runs of m/k: comparisons, single wins, averaged wins, no difference found (by the CI of the paired difference, uncorrected for the number of comparisons) | `equal_compute.csv`, grid cells, N = 40 common instances |
| Table 3 `tab3a_testbeds.tex` | C6 | calibration testbeds LR (log-odds and probability), RF, GBM: cells, sufficient, lowest P(agree), lowest P(agree) against the reference (closed form / TreeSHAP) | `cells.csv`, `model_class == calibration`, `table` in headline, logit_calibration |
| Table 3 `tab3b_redrawn.tex` | C6 | fixed vs redrawn background, per explainer: ranges of both P(agree) and of the paired difference, and how many CIs lie below 0 | `redraw_vs_fixed.csv` (first 50 random-sample instances, R = 10) |
| Table 3 `tab3c_calibration_cells.tex` (*long*, appendix) | C6 | every calibration cell (LR probability and log-odds, RF, GBM; headline random sample, N = 100, R = 10) grouped by model, output space and explainer: P(agree) [CI], verdict, P(agree) against the reference [CI] with the number of reference instances and the reference kind (closed form / TreeSHAP; none for LR probability) | `cells.csv`, `model_class == calibration`, `table` in headline, logit_calibration; `p_vs_ref*`, `n_ref`, `ref_kind` |
| Fig. 5 `fig_redrawn.pdf` | C6 | paired difference redrawn − fixed background in P(agree) at eps = 0.10 with its CI, one marker per dataset × model, per explainer (`kernel`, `perm`); marker and colour by the analysis role's `winner` | `redraw_vs_fixed.csv` (first 50 random-sample instances, R = 10) |
| Appendix | | `tabA_budget_cells.tex` (*long*), `tabA_equal_cells.tex` (*long*), `tabA_dtrend.tex`, `tabA_dtrend_rule.tex`, `tabA_redrawn_cells.tex`, `tabA_secondary.tex` (min–max of the secondary metrics per explainer, headline black-box), `tabA_models.tex` (*long*) | `budget_needed`, `equal_compute`, `dtrend`, `dtrend_rule`, `redraw_vs_fixed`, `cells`, `models` |

Not delivered, and why: the calibration diagnostic figure (no C5 files: the analysis role did not run the diagnostic);
the reference-free d = 279 row of Table 3 (no such dataset in `cells.csv`); a cost-model table (`cost.csv` is the planning
cost model, `runtime.csv` the measured CPU time; neither is a result of the study).

Rules every artefact follows: undecided cells are drawn as undecided, not pass/fail; chance level and CIs are always drawn
or printed; colour is never the only carrier (marker shape, line style); readable in black and white; anonymous.
Counting rules (Outline): a cell is dataset × model × explainer at the explainer's default budget; Fig. 1 and Table 1 use the
random test sample only; grid, stratified, redrawn and calibration rows are never mixed into headline counts.
