# Graphics and PDF placement tools

The paper uses full-width `\linewidth` (5.5 in = 397.485 TeX pt). `plot_style.py` exports native-width vector figures using embedded TrueType fonts (Matplotlib 3.11.2 tested) and a size margin over the presentation target of 8 effective TeX pt. Use `pdffonts` to check the font format in the system-built document. The audit uses PyMuPDF 1.28.2 to read the final PDF's text spans, including rotated labels and math scripts. It does not build the paper.

Run these commands from the directory containing `audit_type.py` (in the integrated paper repository this is `figures/tools/`).

For a tightly bounded vector figure that the paper includes at full width without cropping:

```sh
python audit_type.py path/to/figure.pdf --asset-width-tex-pt 397.485 \
  --min-tex-pt 8 --expect 'GATE RMSE'
```

Check the **system-built** paper's placed tables and figures as well. Get the PDF and its `built-from` from the corresponding `document` branch output, then use page and rectangle coordinates (top-left origin, PDF points) that fully contain the display or table, including notes; this example only illustrates command syntax:

```sh
python audit_type.py path/to/system-built-document.pdf --page 5 \
  --region 108 230 504 575 --min-tex-pt 8 --expect 'GATE RMSE' --all
```

The script returns nonzero for missing expected text (including when extraction cannot find it) or subminimum type. Check selectable text against the actual appearance: a manually chosen rectangle can exclude a label, and a pass does not establish lack of overflows, overlapping labels, good contrast or no raster text. Inspect the final placed display and caption visually at the printed scale. If a label is unexpectedly split for extraction, inspect the spans and pick an unambiguous expected substring; do not treat a path drawn as text as proof of readability.

`render_exposure.py --primary PATH --output PATH.pdf` reads the analysis-owned `sbm_local_1_exposure.csv` and `snap_1_exposure.csv` in the approved primary result directory. It shows only prespecified primary replicate 0, with shares conditional on the observed arm and separately labeled exact `q=1` mass. The final bin excludes that exact mass. Do not use it to infer assignment-averaged exposure or Monte Carlo precision. The renderer rejects missing or duplicate bin rows and inconsistent counts.

`render_alignment.py --summary PATH --output PATH.pdf` reads `own_design.csv` for all three graph seeds at the matched large locality anchors and the fixed SNAP topology. It shows actual aligned-minus-shuffled GATE MSE (each design on its own successful draws) with analysis-owned paired 95% MC intervals. The pictured own-success counts coincide draw by draw; the renderer checks this and reports both-valid counts and the exact symmetric 95% outer interval from the corrected `delta_success_lo` and `delta_success_hi` fields, rather than a degenerate success-difference bootstrap or a Wilson limit. The large anchors are the frozen pre-fit extension; use outputs in which the 1000-draw suite supersedes the duplicate 400-draw prefix. Shapes distinguish the three response curves. Open symbols denote a point without an interval; `n/a` denotes an undefined contrast. If needed `--mse-symlog` uses a symmetric logarithmic scale for the MSE panel with a linear region from -0.1 to +0.1; it does not trim extreme cases.

`render_sign_pair.py --summary PATH --output PATH.tex` reads `sign_pair.csv` for the fixed connected linked-clique graph (seed 1) and arm-affine fits, separately for each coin design. The table distinguishes the share of replicated assignments in the support event, Wilson intervals for that share, maximum gaps on-event and mean absolute fit gaps off-event, with each valid-fit denominator. These empirical counts do not replace the analytic binomial union probability bound or the separate target truth separation.

`render_sensitivity.py --summary PATH --output PATH.pdf` reads the six prespecified `sensitivity.csv` ratio levels for the high/low matched large block-model anchors, preferential attachment and SNAP. Error bars are separate pointwise MC intervals; the connecting lines guide the eye across the discrete grid, not a simultaneous band or a crossing inference. The vertical range is panel-specific. The source `affine` rows share the outcome-free success/geometry diagnostic used for the other core DGPs. Each curve is one graph seed; no graph-population uncertainty is implied.

`render_estimators.py --summary PATH --graph GRAPH --seed SEED --scenario SCENARIO [--design DESIGN] --output PATH.tex` selects a single graph and response in `metrics.csv`. It displays eligible/successful denominators alongside own-success bias, error SD and run RMSE with the analysis-owned MC interval. Ineligible optional learners are absent, not failures. HT RMSE in this display summarizes finite runs, not the rare-event design risk; keep exposure rarity and the analytic floor separate when interpreting it.

`render_coverage.py --summary PATH --graph snap --seed 1 --output PATH.pdf` reads ordinary and bias-aware coverage in `metrics.csv` for the same arm-affine fits. The numeric labels beside each DGP are issued/eligible counts. Coverage error bars are Wilson MC intervals; width markers are mean GATE interval widths, not width uncertainty and not GATE error. The plot includes the correctly mapped affine, quadratic and cubic controls alongside wrong-map and varying-slope stresses.

`render_common_support.py --summary PATH --graph GRAPH --seed SEED --scenario SCENARIO --output PATH.tex` uses `common_support.csv` to compare GATE and factual MSE on identical matched draws where both predictors and both endpoint estimates are valid. A candidate's eligibility may be narrower than all design draws. The separately computed endpoint-only contrasts in `paired_methods.csv` do not substitute for this common-valid comparison.

`table_style.py` outputs native `booktabs` fragments without captions or resizing. Undefined estimates use a text dash; zero counts remain numeric and keep their denominator. Give each table its dataset-specific missingness explanation, units and uncertainty definition alongside the fragment. Decimal formatting applies only to display, never to a direction or significance decision.

Run the fixture tests from this directory with `python -m unittest discover -v`. These tests create disposable layout fixtures, not paper builds or synthetic results.
