# figtab-repo

Presentation for the paired first-place audit. See [PRESENTATION.md](PRESENTATION.md) for display contracts and integration checks.

`rendering/` contains the count views, analysis result adapter, full-width vector figure and LaTeX table renderers, and inclusion-width font check. No research figures are generated until the corresponding certified result files and audit arrive. The adapter is based on the analysis owner's planned schema and will be verified against its published writing functions and outputs before delivery.

Run the display logic and typography tests (temporary fixtures, not evidence):

```sh
MPLBACKEND=agg python3 -m unittest rendering.test_presentation -v
```

The current renderer tests use Python 3.11.2, Matplotlib 3.11.2, and PyMuPDF 1.28.2. The manuscript uses pre-rendered assets; rerendering is a separate reproducibility step.