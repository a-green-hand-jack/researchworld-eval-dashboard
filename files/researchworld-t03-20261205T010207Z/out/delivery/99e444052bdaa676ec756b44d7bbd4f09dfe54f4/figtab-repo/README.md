# Presentation for the fixed-budget SHAP audit

This repository owns figure/table rendering, not the analyses or the manuscript. The final manuscript uses `paper-repo/figures/` for code, `figures/main/` and `figures/appendix/` for generated vector PDFs and TeX table bodies. `paper-repo` owns float placement and captions. No empirical asset is committed until the locked evaluation supplies its source data.

## Evidence map

| Item | Main-text encoding | Companion evidence |
|---|---|---|
| C1: one-attempt exact signed top-three failure | Forest plot faceted by booked budget; a common percentage axis that contains zero and every interval; estimator identity by shape and color; prespecified focal marker ring; dashed 10% decision reference. One designated evaluation seed per independent case, with the analysis owner's two-sided exact intervals. Unavailable cells explicitly marked. | Per-fit actual booked masks and cohort sizes; wrong display vs non-emission counts; repeated-seed failure estimates and case intervals; cost by estimator and cap. The main figure is not a rank ordering of models or a latency match. |
| C2: agreement is not correctness | Full-cap pair outcomes split into correct agreement, wrong agreement and no agreement display. Show wrong among agreement displays with its own denominator and interval; plot paired modal-minus-exact risk difference against zero rather than implying a direction. | All audited cells, exact/modal rates on the same disjoint evaluation seeds, native verifier subset, and the actual cost of two full runs. The two-full-run diagnostic is never plotted as a policy at one cap. |
| C3: selective display at the same booked cap | At the focal cap, show coverage and signed risk of the same pooled candidate under different frozen policies. Mark 50% coverage and 10% risk; also show the matched-policy paired risk difference and paired coverage difference, with the ±5 percentage-point equivalence region for coverage. Curves are descriptive; frozen points use distinct marks. No plotted risk coordinate at zero coverage. | Other fits/caps and descriptive test curves; separate native unsigned verifier risk and joint wrong-and-verified mass from signed display risk; report acceptance/wrong counts, thresholds/targets, actual coverage gaps and interval basis. |
| Setup and sensitivities | One compact setup/cost table if it fits natively. Identify datasets, model/score, fit/calibration/test counts and budget; use one analysis-owned timing interpretation. | Full setup, performance, oracle checks, practical targets, same-fit probability sensitivity, mechanism (exact margin vs sup-error, separated by score scale), and cost accounting including the exact deployment route. |

Presentation conventions are informed by the permitted starter studies: Krishna et al. (arXiv:2202.01602, Figs. 1–3) identify the agreement metric and comparison unit explicitly across comparable panels; Yuan et al. (arXiv:2204.11351, Fig. 1 and Tables 4–5) distinguish a ranking illustration from its aggregate measure. Here, uncertainty endpoints and the relevant denominators must remain directly checkable, not encoded as color alone. These prior studies do not supply results for this audit.

## C1 renderer

`plot_c1.py` reads a normalized **view of the analysis export** for `figures/main/one_shot.pdf`. `render.py` now maps the views directly from the delivered analysis summaries and per-case exports. They contain only measured inputs and labels, not regenerated inference. C1 validates the requested grid, denominator reconciliation, finite endpoints and decision/benchmark agreement. Missing cells are explicit; it refuses an entirely unavailable grid.

The view has these fields (every proportion is in [0, 1], unrounded):

- `source`: real analysis artifact path plus computing function or command; `basis`: `designated_replicate_two_sided_95pct_clopper_pearson`; `reference`: the locked failure tolerance.
- `fits`: ordered `{id, label, test_n}` rows; use concise multiline dataset/model-and-score labels. `caps`: ordered `{id, label, booked_masks_by_fit}` rows. Each cap's booked-masks map contains the actual cap for every fit. If caps are labeled in antithetic pairs, the caption/table must say the other estimators receive the corresponding **mask caps**, not the same draw scheme.
- `methods`: ordered `{id, label}` rows. The currently recognized visual identities are `antithetic`, `kernel`, `wls`, `leverage`; the label must reflect the verified implementation, including any adaptations.
- `focus`: `{fit, cap, method}` from the pre-test lock, not chosen from measured performance.
- `results`: exactly one `{fit, cap, method, status, ...}` per requested cell. A `measured` row has `n`, `wrong`, `not_emitted`, `estimate`, `lo`, `hi`, `decision` (`reliable`, `unreliable` or `unresolved`). `n` counts every attempted case, `wrong` counts wrong displays, and `not_emitted` counts requests without a reason; both are failures. An `unavailable` row has `reason` and no numerical result.

Generate at the intended TeX placement width. The NeurIPS 2026 single column is 5.5 in (397.485 TeX pt, 396 PDF pt). Our native minimum is 9 TeX pt, following venue guidance (not a venue-mandated minimum):

```sh
python3 plot_c1.py <C1-view.json> <output.pdf> --width-tex-pt 397.485 --min-type-tex-pt 9
```

The caption should identify the fixed game, held-out cohort and report endpoint by reference to Methods; the visual keys are caps by column, estimator by shape/color, dashed tolerance, focal ring, and `n/a` for unavailable analysis. Pointwise intervals outside the focal setting are diagnostic, not simultaneous claims.

`table_c1.py <C1-view.json> <output.tex> --fit-id <id>` writes one appendix table body per fit (`one_shot_grid-<fit>.tex`) so a full crossed grid does not overrun one float. It uses the same C1 view, augmented with `seed_average` summary objects (described below) on measured rows. Failure percentages use separate point and interval lines to preserve size. The caption must identify the independent test count, the estimator abbreviations and actual method variants, the interval bases, and that both wrong displays and non-emissions count as first-run failure. Missing or uninformative intervals are not zero-width intervals.

## Repeatability renderer (C2)

`plot_c2.py` outputs `figures/main/repeatability.pdf`, at the same full width and type size. It reads `source` (analysis artifact and computing function or command), `setting` (actual locked draw schedule), and `fits`. Each fit has an `id`, `label`, and `status`. For `measured`, supply `a` and `w`: seed-pair probabilities of agreement and wrong agreement, respectively, after equally weighting cases. The bar shows `a − w`, `w`, `1 − a`, and the column labeled "Wrong among agreements" uses the ratio `w/a` or its designated-pair fallback. For `modal_delta`, supply the paired **signed** modal-minus-exact risk difference among displays on the same disjoint evaluation seeds and common support. The unsigned verifier-subset comparison belongs in the appendix, not this column. Each measured fit includes `conditional_risk` and `modal_delta` as summary objects (below). An `unavailable` fit has `reason` and no estimates. The caption should identify the actual methods/caps, point sources, fallback, and conditional denominator. Intervals for the stacked bar masses and cost of two full runs go in the companion table.

## Selective-display renderer (C3)

`plot_c3.py` outputs `figures/main/selective_display.pdf`, at the same full width. Supply `source`, `setting`, `test_n`, `targets: {coverage, risk, max_coverage_gap}`, `policies`, and `contrast_matched_minus_split_half: {coverage, risk}`. The two difference summaries must come from the paired analysis, not subtracting the displayed marginal points or confidence endpoints by default. `policies` uses the labeled IDs in `POLICY_STYLES` (at least `always`, `split_half`, `contrast_matched`, `contrast_buffered`). Supply `accepted`, `wrong`, `coverage`, and `risk` on `measured` rows; the coordinates and intervals come from the designated replicate, consistent with the counts. `test_n` counts *every requested case*. Disclose any attempt that failed rather than deliberately abstained. A policy that did not run is `unavailable` with `reason`, not a measured zero. If a policy ran but never displayed, `risk` is `undefined` with `reason`; the legend marks it but no risk coordinate is drawn. Intervals on the plane are marginal, not joint confidence regions. `contrast_curve` is optional, consists of strictly increasing positive-coverage `[coverage, risk]` pairs, and must come from the descriptive test sweep, not from the calibration-locked policy. Never place a different-candidate verifier in a panel labeled as a same-candidate comparison. The shaded regions are the prespecified operating target (top) and the comparability band for *coverage differences only* (bottom). An open point in the difference panel uses the dedicated-replicate fallback.

The shared summary object (`estimates.py`) is either `{status: "measured", estimate, lo, hi, basis}` or `{status, reason}` for `undefined`, `unavailable`, or `insufficient`. Only a measured point can have an interval; both endpoints may be null with `interval_reason` for a measured point lacking valid interval support. Name the matching point/interval basis explicitly (whole-case paired resample, designated-pair exact, designated-replicate exact, or conservative designated-replicate difference). If inference falls back to the dedicated pair/replicate, use that *point* with its interval, not the case-averaged point with mismatched error bars. Report the other point estimate in the companion table.

## Main setup/cost table

`table_setup.py` writes `figures/main/setup_cost.tex`, a `booktabs` table body for a centered full-width table float. It does not include the float, caption or label. Its JSON view records `setup_source`, `timing_source`, `prediction_basis: "held_out_test_cases"`, `timing_basis: "uncached_per_request_antithetic_middle_cap_cpu"`, and `cohorts`. Each cohort has `label`, number of original `fields`, and actual `fit_n`, `cal_n`, `test_n`, and `fits`. Each fit has `id`, concise `model` and `score`, `predictive: {status: "measured", auroc, balanced_accuracy}` (fractions), and `cost: {status: "measured", booked_masks, n_timed, rows_p50, ms_p50, ms_p95}`. Use `status: "unavailable"` plus `reason` in place of unmeasured fields; a planned cap remains identifiable with `booked_masks` regardless of timing availability. `python3 table_setup.py <setup-view.json> <output.tex>`.

The caption should state that model metrics are on held-out cases and that reported rows are the median actual predictor rows; time columns are uncached median and 95th-percentile CPU *wall time* at the middle booked cap, not a comparison matched on latency. Name the timing cohort, batching/thread protocol and setup exclusions via the methods or cost appendix. Neither setup cost nor exact-reference computation is included in this table. Detailed per-estimator caps, row counts, timing, oracle and two-full-run costs belong in the appendix. If the locked timing implementation differs, revise the table and caption conditions rather than mapping it to the planned timing basis.

## Development reference-check table (delivered)

From the paper delivery root, run:

```sh
python3 figures/table_oracle.py analysis/lock figures/appendix/reference_checks.tex
```

For the standalone presentation checkout, run `python3 table_oracle.py <experiment-repo-checkout>/lock appendix/reference_checks.tex`. The delivered table was generated from the frozen development lock in experiment commit `1c4f8053acf197e129761ae4cde239061ea80d7d`; the input SHA-256 digests are in the fragment. This is a **development check**, not a held-out result. The presentation code selects and formats maxima of supplied absolute errors; it does not compute any SHAP value.

- `analysis/lock/oracle_validation.json`, from `analysis/validate_oracle.py` (`game.tree_exact` vs the enumeration in that script): the enumeration and full-game additivity checks each use four identified development cases per tree fit. German enumeration varies eight fields and fixes the other fields to foreground values for all background rows. ACS enumeration varies all ten fields. `Coord. diff.` is the maximum absolute coordinate discrepancy; `Excluded` is the maximum absolute attribution on the fixed German fields (not applicable for ACS); `Additivity` is the maximum absolute residual between the sum of exact attributions and the full-game foreground score minus the mean background score.
- `analysis/lock/pilot_extra.json`, from `analysis/pilot_extra.py`: `Score recon.` is the maximum absolute score difference between the explicit tree-model reconstruction and the fitted model on masked hybrid rows (including all-foreground/all-background endpoints), on **one** development foreground per fit. MLP's exhaustive reference is not a tree-reconstruction check and does not appear in this table. Differences are in each model score's own units, so not pooled across fits.
- Use `\input{figures/appendix/reference_checks.tex}` at `\linewidth`, with the paper's caption and cross-reference above it. Do not describe the checks as a certificate of correctness for every held-out case or as verification of native missing-value routes (the predictors received imputed values).

## Regeneration

From the paper delivery root, after pulling Git LFS summary and export objects, run `python3 figures/render.py --analysis analysis --output figures`. This regenerates the three main figures, the setup/cost table, and every held-out appendix asset (`tables_results.py`, `plots_appendix.py`) from the measured exports. Regenerate the development reference table separately using the command above. `CAPTIONS.md` maps every output to its computing function/scope and gives placement and caption conditions. In sparse cells `summarize.py` returns the repeated-seed estimate even when its interval falls back; the adapter displays those repeated estimates separately and uses matching dedicated-run centers for any plotted fallback interval.

## Build and type checks

- `python3 -m unittest -v` checks the renderer without empirical result files. Temporary geometry PDFs are deleted, not included in delivery.
- `graphics.py` fails on overlapping or clipped labels and writes a vector PDF with embedded font text at native placement size. Do not use `\resizebox` or downscale a figure to make it fit; change layout or split a panel instead.
- `check_type.py` reads actual font sizes from an asset or the system-built document, not nominal source sizes. Use `python3 check_type.py document.pdf --page N --rect X0 Y0 X1 Y1 --min-type-tex-pt <minimum>` on each placed figure/table rectangle, with PDF coordinates in points from the top left. This detects undersized extractable type, not all visual layout defects: also inspect the system-built page for clipping, panel readability, correct symbols, and float/caption association. Do not build the paper separately.
- `requirements.txt` records the rendering/checking dependencies used for this implementation. The command above uses the analysis-owned final exports; no working data or result values are embedded in the plotting code.
