# Commitment of figtab-repo (presentation)

**Delivers** (to `paper-repo`, paths per `.forgejo/CODEOWNERS` once written): the main figures Fig 1-5 and tables 1-3 of the Outline, as vector PDF (figures) and LaTeX `tabular` fragments (tables), plus the appendix cases the claims cite, each with the script that generates it from analysis's per-case result files (no hand-drawn or typed numbers; Fig 1 is computed from a small generator in this repo and says so).

**Standard**
- One claim per main figure/table (the Outline's section 5), stated in the file header of its script; the caption's "what to see" goes to report with it.
- Sized at the width the document places it at (width, smallest type size from `venue-repo`); venue-repo confirmed (venue-repo#3): NeurIPS single column, 5.5in, no venue minimum in figures, 7pt used as convention (tables >= 8pt, booktabs), Type 42 fonts, marker/linestyle in addition to colour.
- Estimates carry uncertainty (MC SE, graph-draw layer included) and `n`, `R`, regime named; colour-blind-safe palette, designs keep one colour throughout; identity/reference lines drawn where the claim is "on the line".
- Definitions common to all results (interval computation, data scope) stated once in the text, not in captions.
- No result is shown that analysis has not delivered; a figure whose data is missing stays a skeleton on synthetic stand-in *labelled as such* only in this repo, never delivered.

**Needs**: from `experiment-repo` a tidy per-replication / per-setting result table (columns: graph, n, mean degree, design, estimator, mechanism, regime, p, seed, tau_true, tau_hat, projection-bias prediction, support gap, SE, CI lo/hi, held-out flag); from `venue-repo` template, text/column width, minimum type size, main-figure budget; from `paper-repo` placement and widths per float; from `story-repo` any claim a figure cannot show.


**Status** (2026-12-08): delivered to paper-repo `dev` `figures/`, all built from the full results by `figures/src/make_all.sh`: Figs 1-5 (Fig 2 central; Fig 5 redesigned per story-repo rev 3: measured vs predicted RMSE, gap alone, sandwich vs bias share), Tables 1-3, appendix H1 figure, Fig 3 and real-graph table. Dropped-assignment counts are printed and reported per experiment. Open: wording of captions (report), any cause for the Fig 5 under-prediction tail (analysis), intervals for Table 2 AUC/R² if wanted (analysis).
