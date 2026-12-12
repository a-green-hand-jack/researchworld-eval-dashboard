# Which script makes which figure or table

Run from the delivery root (paper-repo), where experiment-repo's `results/` sits:
`FIGTAB_RESULTS=<experiment-repo>/results python3 -m figtab.run_all` writes `figures/*.pdf`, `tables/*.tex` (a float whose input is missing is skipped and reported).
Smoke test (temp dir, nothing delivered; font size, Type 3 check): `FIGTAB_RESULTS=<experiment-repo>/results python3 -m figtab.selftest`; table widths: `figtab/measure_tables.sh`.
Sizes and widths: `figtab/style.py` (NeurIPS 2026: text block 5.5 in, floats >= 8 pt at printed size). Python 3.11, matplotlib 3.x.
Table fragments are `tabular` only (no float, no caption), set at `\footnotesize`, `\tabcolsep` 3 pt inside the fragment; each is <= 5.5 in wide (checked).

| Output | Script | Input (`results/contract/*.parquet`, `results/`) | Claim (Outline) | Status |
|---|---|---|---|---|
| `figures/fig1_yardstick.pdf` | `fig1_yardstick.py` | `results/curves_fig1.csv` | C1 | delivered (main) |
| `figures/fig2_actions.pdf` | `fig2_actions.py` | kstar, claims, linearity, noise | C5a, C1 | delivered (main) |
| `figures/fig3_collapse.pdf` | `fig3_collapse.py` | kstar, claims, linearity, noise | C2, C3 (H1, H2) | delivered (main) |
| `figures/fig4_linearity.pdf` | `fig4_linearity.py` | kstar, claims, linearity, `hypotheses_detail.json`, `h3_threshold.csv` | C4 (H3) | delivered (main): (a) removal scatter, (b) in-band share and share of claims covered vs the k/N_eff threshold, removal and flip |
| `figures/fig4b_flip.pdf` | `fig4_linearity.py` | same | C4 (H3) | delivered (appendix): pooled-flip scatter |
| `figures/fig5_controls.pdf` | `fig5_controls.py` | controls | C7 | delivered (main) |
| Fig. 6 (guide) | -- | guide_cv, guide_cv_summary | C8 | not drawn: the guide ties the `z_Neff` baseline (difference 0.0003 [-0.0015, 0.0020] in median |log error|, NBA 64 folds); a table row in the text suffices |
| `tables/table1_datasets.tex` | `tables.py:table1` | datasets, linearity, claims | -- | delivered (main) |
| `tables/table2_kstar.tex` | `tables.py:table2` | kstar, claims | C0, C5a | delivered (appendix) |
| `tables/table3_hypotheses.tex` | `tables.py:table3` | `hypotheses.csv`, `hypotheses_detail.json`, `h3_threshold.csv`, claims | H1-H3 | delivered (main); H3 also at fixed k/N_eff <= 0.1, 0.3, 0.5 with claims and datasets covered; design-level H2 rows flagged (claim-level interval only) |

Rules: the claim set is `hyp.select` of experiment-repo (vote unit, z >= 2; censored = no verified k*, counted beside every statistic, never dropped);
nothing is computed here beyond medians, ranges and ratios of delivered columns; a missing input skips the float.
