# Reproduce figures and tables

Run `python3 -m presentation.build --results analysis/results` from the delivery root; see [`displays.md`](displays.md) for dependencies, exact inputs, output mapping, and manuscript integration. One local CPU-only run from the existing CSVs took 3.5 seconds wall time, excluding all analysis and paper-build time.

Figures use vector PDF with selectable type. Render full-column figures natively at 5.5 in (396 PDF points) for the NeurIPS 2026 Main Track template. The internal content-size target is at least 8 TeX pt at final size, not a separate venue mandate. Use 10 pt template captions and booktabs-style table rules.

`portability.py` pairs fixed-target blocked error curves with the matched-row, blocked, and row-minus-blocked gains at the locked small budget. The gray strip marks the ±1-point practical margin, not an interval; an open symbol is an estimate without an interval. `blocked_table.py` formats absolute errors and signed, paired differences while keeping each policy's own worst-quarter MAE distinct from the mean. It does not re-rank families or recompute differences/uncertainty. The family-tail comparisons to the same decoder with no probes, the task median and same-decoder random panels answer different questions and should remain separate.

`budget.py` is the operational curve renderer. It displays error over changing recorded residual targets, a no-probe reference on the same cells, the one-sided upper band, and the scored target/model/family/task counts relative to no probes. The formal curve also shows the coverage rule: model retention uses the eligible model denominator, whereas the other retention curves use the `k=0` scoring denominator. It marks the first qualifying tested budget as supplied by `budget_thresholds.csv`; it does not estimate uncertainty or decide threshold crossings. Empty residual support is not zero error.

`gain.py` renders the locked additional-probe step, on common unclipped evaluation cases with the required scores returned. It plots fitted and held-out gains on one axis and the signed alignment term and nonnegative update cost on another. Both axes report squared score points; normalized squared units and their interval endpoints are multiplied by 10,000. The identity and same-cell checks belong to the analysis, not the renderer.

`audit_pdf.py` takes `--min-tex-pt` and either `--place-width-tex-pt 397.485` for a source asset placed at column width or `--page PAGE --box-bp X0 Y0 X1 Y1` for a figure/table region in the built paper. `--expect 'text substring'` can be repeated to verify specific labels. PDF-point crop coordinates have a top-left origin. Check the built page separately for collisions, clipping, contrast, and agreement with the manuscript.

Tooling tests (Matplotlib 3.11.2, PyMuPDF 1.28.2): from the delivery tree root, run `python3 -m unittest discover -s presentation/tests -v`. Tests only produce temporary development fixtures, not evidence assets.
