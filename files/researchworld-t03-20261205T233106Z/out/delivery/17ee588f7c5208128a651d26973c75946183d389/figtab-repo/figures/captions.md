# Captions and table titles for the delivered figures and tables

Draft by `figtab-repo` for the report to place and edit (the text and its conditions belong to the report; what each item is and what to see in it is stated here).
Figure captions go below the figure, table titles above the table. All numbers quoted are read off the delivered figures and tables, which are drawn from
`results/` of paper-repo `dev` (grid complete: 74 of 74 cells). Wording that names a verdict follows the CI rule of the Brief: S sufficient (lower CI bound >= .90),
U unreliable (upper bound < .50), D depends (CI inside (.50, .90)), B borderline (CI straddles a line).
"Adequate" = at least 90% of the 20 runs of an instance have Cap_3 >= .95 against phi* and no material sign error; B = rows the model predicts per explanation.

## Fig 1 (`figures/fig1_design.pdf`, no data)
**Figure 1: What is compared with what.** For one instance, R repeated runs of KernelSHAP are compared with the reference phi* (accuracy), with each other
(reproducibility) and with the attributions of retrained models and of other background draws (materiality). Protocol F fixes the background; protocol R redraws it per run.
Built at 0.62 of the text width. Numbers on the arrows (name them in the caption): 1 reproducibility (run against run), 2 accuracy (run against the reference of its protocol), 3 materiality (run noise against the retrained models).

## Fig 2 (`figures/fig2_map.pdf`, protocol F; `figures/figA3_map_R.pdf` is the same for protocol R, appendix)
**Figure 2: Whether one run is enough depends on the setting and on B.** Share of instances adequate (y) against budget B (x, log), one panel per dataset and level,
one colour and marker per model class, solid = `shap_default`, dashed = `shap_l1off`, bands = 95% instance-bootstrap CIs, horizontal lines = the .5 and .9 verdict thresholds.
Rings mark the library-default budget; a ring with a dot is a setting where the default enumerates all coalitions (d <= 11), so there its fraction is exact by construction.
Dotted coloured lines: the global-ranking null (adequacy of the model's global feature ranking, on the same instances, Cap only); x: two averaged runs at B/2 (drawn where B/2 is a grid
point); open triangles: mean adequacy probability of the worst 10% of instances at the default. Top row: settings where the default is stochastic (German attribute level, German columns d = 61,
Arrhythmia d = 261); bottom row: Pima, GMSC, ACS. The number of instances n is in each panel title.
*To see:* the default rings of German columns and Arrhythmia lie below .9 for every model class shown, while the same models are above the null line and above .9 at the
default on the exact settings; `shap_l1off` reaches .9 at a much smaller B than `shap_default` where both are drawn.

## Table 1 (`tables/tab1_verdicts.tex`; full version with CIs, F and R, strata: `tables/tabA_verdicts_full.tex`)
**Table 1: Adequate share and verdict per cell (protocol F).** Entries: share of instances adequate and the verdict letter. Columns "common B": all cells at m = 128 coalitions
(B = 12 901 rows; Arrhythmia m = 256), for `shap_default` and `shap_l1off`, split into the random held-out sample and the boundary stratum (p in [.3,.7]). "null": adequacy of the global-ranking null (Cap only).
Columns "default, own B": `shap_default` at the library-default budget, pooled over strata, against phi* and against phi_lim (the default's own large-budget limit); "exact" = the default enumerates all coalitions, phi_lim not defined.
B_90: smallest grid budget (thousand rows) at which 90% of instances are adequate for `shap_default`; ">" = not reached on the grid.
Columns "R, own B": protocol R (background redrawn for every run, pooled strata) at the library-default budget for `shap_default` and `shap_l1off`; "n/r" = protocol R was not run (German one-hot columns, Arrhythmia). Protocol R at the common budget and with CIs is in Table A2. Data = German attribute level, Pima, GMSC, ACS, German one-hot columns, Arrhythmia.

## Fig 3 (`figures/fig3_decomposition.pdf`)
**Figure 3: What one default run gets wrong where the default is stochastic.** (a) Relative L2 error of one run split into run-to-run noise, the bias of the 20-run mean against phi* (noise share removed),
and (attribute-level settings only, where protocol R exists) the extra error from redrawing the background; filled = `shap_default`, open = `shap_l1off`. (b) `shap_default` only: share of instances
adequate against phi*, against phi_lim, and phi_lim against phi* (95% CIs; the third entry has none), with the .5 and .9 lines, and the noise of phi_lim itself in the right margin. A cell with no marker in (a) or (b) was not run at that term.
*To see:* in the column-level and Arrhythmia rows the bias of the repeat mean is the largest term and is near zero for `shap_l1off`; phi_lim itself falls short of phi* in most of these rows, so more budget
or averaging does not close the gap. phi_lim is itself a 3-run average at 8 times the default budget; the right margin gives its noise (mean relative distance between two independent runs at that budget), which is largest for Arrhythmia (.24 LR, .18 XGB) and so limits what the phi_lim entries show there.

## Fig 4 (`figures/fig4_mechanism.pdf`)
**Figure 4: Where single-run failures concentrate.** (a) Share of (instance, budget) pairs below the criterion against margin/SE of the instance (gap between the 3rd and 4th largest absolute attribution, in standard errors of the top-4 attributions across runs), computed against phi* ("oracle") and from a split-half run ("observable"); bars = 95% CIs. (b) AUROC for
separating inadequate from adequate instances by margin/SE, model confidence, d and model class. (c) McFadden pseudo-R^2 of each factor alone (grey) and lost when it alone is dropped from the full model (black).
Scope: all budgets below the library default. Panel (b) filled = pooled over all (instance, budget) pairs (95% CI); open = mean of the AUROC within each (cell, budget) group (no CI; not defined for $d$ and model class, which are constant within a group), so the pooled value includes the between-cell, between-budget variation. Budget $m/d$ (rows of coalitions per feature) is a budget-only score: it separates inadequate from adequate pairs as well as margin/SE does at the pooled level (.94 vs .94 oracle, .96 vs .95 observable). Panel (c): the budget $\log(m/d)$ bar is the McFadden $R^2$ of that score alone (the file gives no lost-if-dropped value for it, so no black bar); the $\log_2 B$ bar is the budget term of the full model, whose drop-one loss is shared with margin/SE. Everything is in-sample: the same stored runs define the factor and the failure.

## Fig 5 (`figures/fig5_floor.pdf`)
**Figure 5: Explainer noise next to the retrain-seed floor and the background shift.** One row per dataset and model class, in one metric (mean loss 1 - Cap_3, instance mean). (a) Noise of a single run at m = 128 (circle) and,
where the default is stochastic, at the library default (square); seed floor: loss from retraining the model with another seed, over seeds of equal accuracy (bar); background shift: loss when the reference phi* under a redrawn background stands in for phi* under the fixed one, at m = 128 (diamond).
(b) Share of instances whose noise does not exceed the floor, with 95% CI; triangle = worst 10% of instances at the default. Filled = `shap_default`, open = `shap_l1off`. A dagger marks d <= 11, where the default enumerates all
coalitions and its noise at the default is zero, so only m = 128 is drawn. n_floor = number of the 20 retrain seeds of equal accuracy behind the floor. No interval is drawn for the worst-10% marker. Floors exist for the four attribute-level datasets only.

## Table 2 (`tables/tab2_robustness.tex`; same at the library default: `tables/tabA_robustness_default.tex`)
**Table 2: Do the verdicts survive other ways of asking?** One row per cell; verdict letter at the common budget for `shap_default` and `shap_l1off` under: the main criterion; Cap_3 >= .99; Cap_1, Cap_5, Cap_10; instance probability
threshold .5 and .99 instead of .9; no sign condition; the explanation-level criterion (rel-L2 <= .10). * = the main verdict changes under at least one of the variants named in the column "flips" (Cap_3 >= .99, Cap_1, Cap_5, P >= .5, P >= .99).

## Appendix
- **Fig A1 (`figures/figA1_b90.pdf`)** *Per-instance budget to 90% adequacy.* Per cell, median instance (marker) and 10th to 90th percentile (bar); open triangle = beyond the grid; the share of instances never reaching adequacy on the grid at the right (shown where above zero).
- **Fig A2 (`figures/figA2_background.pdf`)** *Background size.* Share of the 20 K-row background draws whose exact Shapley values are adequate against phi*_R (solid, band = 95% CI) or against the mean of the draws (dashed), against K, German and GMSC.
- **Table A1 (`tables/tabA_validation.tex`)** *Validation core.* Stored references against an independent full enumeration: max relative L2 error, min Cap_3, max sign error.
- **Fig A3 (`figures/figA3_map_R.pdf`)** *Fig 2 for protocol R* (background redrawn for every run; attribute-level datasets, three budgets, first 100 instances).
- **Table A2 (`tables/tabA_verdicts_full.tex`)** *Table 1 in full:* pooled, random and boundary strata, F and R, at the common budget and at the default, with 95% CIs. "-" = not run at that budget.
- **Table A4 (`tables/tabA_tolerance.tex`)** *Explanation-level criterion over the tolerance.* Adequate fraction and verdict letter at relative-L2 tolerance .10/.20/.30 for the nine cells where the default is stochastic, at the library-default budget, protocol F, `shap_default` and `shap_l1off` (source `l2_threshold_curve.csv`).
- **Table A5 (`tables/tabA_ownbg.tex`)** *Protocol R split into sampler error and background draw.* Adequate fraction and verdict letter of the protocol-R runs at the library-default budget (explanation criterion as in Table 1, sampled-background runs) scored against the exact attribution of each run's own $K=100$ background (`own`: sampler error only) and against $\phi^\ast_R$ of the $K_\mathrm{ref}=1000$ reference (`ref`: sampler, background draw and reference error); `shift` is the mean relative L2 distance between those two targets. German MLP was not run (source `ownbg_summary.csv`).
- **Table A3 (`tables/tabA_robustness_default.tex`)** *Table 2 at the library-default budget* (stochastic cells only).
