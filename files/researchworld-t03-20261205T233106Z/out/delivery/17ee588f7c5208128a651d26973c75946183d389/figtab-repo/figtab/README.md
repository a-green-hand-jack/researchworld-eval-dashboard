# figtab — generators for the paper's figures and tables

Numbering follows the Outline (rev 6). Every generator takes its input and output paths as arguments and reads only `experiment-repo`'s `results/` files
(schema: `results/README.md`); a cell that is not in the files, or has `complete = 0`, is left out, never filled. Layouts were checked on invented fixtures
kept outside the repo; figures and tables with data are drawn from the complete grid (74 of 74 cells, paper-repo `dev` 7b61748).

| Output | Command | Reads (`results/`) | Status |
| --- | --- | --- | --- |
| `figures/fig1_design.pdf` | `python3 figtab/fig1_design.py OUT.pdf` | none (symbols only) | delivered |
| Fig 2 verdict map (six panels: top row default stochastic, bottom row exact) | `python3 figtab/fig2_map.py results/cell_summary.csv OUT.pdf [F\|R]` | `cell_summary.csv` | delivered (`figures/`, `tables/`) |
| Fig 3 error decomposition (C6) | `python3 figtab/fig3_decomposition.py results/cell_summary.csv results/decomposition.csv OUT.pdf` | `cell_summary.csv`, `decomposition.csv` | delivered (`figures/`, `tables/`) |
| Fig 4 mechanism (C3) | `python3 figtab/fig4_mechanism.py results OUT.pdf` | `mechanism_bins.csv`, `mechanism_auroc.csv`, `variance_attribution.csv` | delivered (`figures/`, `tables/`) |
| Fig 5 noise vs seed floor vs background (C5) | `python3 figtab/fig5_floor.py results/floor_summary.csv OUT.pdf results/decomposition.csv` | `floor_summary.csv` (`*_m128`), `decomposition.csv` (`loss3_target_shift`) | delivered (`figures/`, `tables/`) |
| Table 1 verdicts | `python3 figtab/tab1_verdicts.py results tables/tab1_verdicts.tex main` (`full` for the appendix table with CIs, F and R) | `cell_summary.csv`, `cell_summary_by_stratum.csv`, `cell_curves.csv` | delivered (`figures/`, `tables/`) |
| Table 2 verdict robustness | `python3 figtab/tab2_robustness.py results tables/tab2_robustness.tex common` (or `default`) | `cell_summary.csv` | delivered (`tables/`); needs `graphicx` |
| Appendix Fig A1 B90 distribution | `python3 figtab/figA1_b90.py results/cell_curves.csv results/cell_summary.csv OUT.pdf` | `cell_curves.csv`, `cell_summary.csv` | delivered |
| Appendix Fig A2 background size | `python3 figtab/figA2_background.py results/bgstudy_summary.csv OUT.pdf` | `bgstudy_summary.csv` | delivered (all six models; German MLP landed) |
| Appendix Table A1 validation core | `python3 figtab/tabA_validation.py results OUT.tex` | `validation_summary.csv` | delivered |
| Appendix Table A4 tolerance | `python3 figtab/tabA_tolerance.py results OUT.tex` | `l2_threshold_curve.csv` | delivered |
| Appendix Table A5 own background | `python3 figtab/tabA_ownbg.py results OUT.tex` | `ownbg_summary.csv` | delivered |
| Appendix Fig A3 / Table A2 / Table A3 | `fig2_map.py ... R`; `tab1_verdicts.py ... full`; `tab2_robustness.py ... default` | as above | delivered |

Captions and table titles (draft for the report): `figures/captions.md`.

`style.py` holds widths, minimum type size (8 pt; math indices at 10 pt so they print at about 7 pt) and the colour-blind-safe palette (Okabe–Ito), fixed per model class
across all figures. Tables are tabulars only (booktabs, no vertical rules); the report places them, writes the titles above them and the captions of figures below.
Verdict letters: S sufficient, D depends, U unreliable, B borderline (the CI straddles a line). Common budget for cross-dataset verdicts: m = 128 coalitions
(B = 12 901 rows), Arrhythmia m = 256, as in `PREREG.md`.


**Placed widths.** Each figure is built at the width the text places it at, so LaTeX does not rescale it and 8 pt text prints at 8 pt: Fig 1 `width=0.62\linewidth`, Fig 2 and Fig 5 `\linewidth`, **Fig 4 `\linewidth` (2.98 in high)**, Fig 3, Fig A1-A3 `0.9\linewidth`. `style.placed(frac)` holds the rule.

Mathtext indices (subscripts, superscripts) are kept at 7 pt: `style.apply()` sets mathtext's shrink factor to 0.875 instead of 0.7; all other text is 8 pt, and the smallest type in every delivered figure is 7 pt (checked with PyMuPDF on the PDFs).
