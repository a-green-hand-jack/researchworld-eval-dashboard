# Figure/table → script → input

Every item is drawn by one script from result files of `experiment-repo` (`results/`, read-only; schema in `results/README.md`). Nothing is typed by hand. Items are listed by the number the paper prints (`paper-repo` `dev` 7e2472a, in order of appearance); the file name is the one `paper/` includes. Claim numbers are those of the `Outline` page of `story-repo` (rev. 6).

| Printed | Where | Claim | File | Script | Input |
|---|---|---|---|---|---|
| Fig. 1 corner picture | intro | thesis | `fig1_corner.pdf` | `figures/src/fig1_corner.py` | `results/fig1_corner.parquet` (one draw) |
| Fig. 2 variance and interval coverage, model correct | §5.1 | C1/C1b | `fig2_anatomy.pdf` | `figures/src/fig2_anatomy.py` | `results/summary/e1.csv`, `e1b.csv`, `e9.csv` |
| Fig. 3 projection bias, bias/sd regime | §5.2 | C2 | `fig3_projection_bias.pdf` | `figures/src/fig3_projection_bias.py` | `results/summary/e2.csv`, `e2b.csv` |
| Fig. 4 regression vs HT/Hájek/DM | §5.3 | C3 | `fig4_crossover.pdf` | `figures/src/fig4_crossover.py` | `results/summary/e3.csv` |
| Fig. 5 collapse in Z0+Z1 and (d_hm, p) | §5.4 | C4 | `fig5_collapse.pdf` | `figures/src/fig5_collapse.py` | `results/summary/e4.csv`, `c4_variance.csv`, `c4_bias_loo.csv` |
| Table 1 mechanism × method | §5.5 | C5 | `tab1_method_mechanism.tex` | `figures/src/tab1_method_mechanism.py` | `results/summary/c5_cells.csv` (medians checked against `c5_table.csv`) |
| Table 2 paired wins | appendix A | C3 | `tab_wins.tex` | `figures/src/tab_wins.py` | `results/summary/c3_pairs.csv` |
| Fig. 6 graph error (H4), 2×2 | appendix B | C5 | `fig6a_h4.pdf` | `figures/src/fig6a_h4.py` | `results/summary/h4_table.csv` (grid e11) |
| Table 3 wins/losses by mechanism | appendix B | C5 | `tab1_counts.tex` | `figures/src/tab1_method_mechanism.py` (same script as Table 1) | `results/summary/c5_cells.csv` |
| Fig. 7 diagnostic | appendix C | C6 | `fig7_diagnostic.pdf` | `figures/src/fig7_diagnostic.py` | `results/summary/c6_rank.csv`, `c6_cover_cells.csv`, `c6_flag.csv`, `c6_auc_by_mech.csv` |
| Table 4 interval coverage | appendix D | C6 | `table2_coverage.tex` | `figures/src/table2_coverage.py` | `results/summary/c6_cover.csv` |
| Fig. 8 step location, REG-L vs DM vs Hájek against θ−p, oracle-δ Hájek as a bound | appendix E | C3 | `fig_step_location.pdf` | `figures/src/fig_step_location.py` | `results/summary/c3_map.csv` (grid e12) |
| Fig. 9 GCR vs cluster scale | appendix F | C7 | `fig6b_gcr.pdf` | `figures/src/fig6b_gcr.py` | `results/summary/e5.csv` |

Files keep their earlier names (`fig6a_h4`, `fig6b_gcr`, `tab1_*`, `table2_*`) because the paper includes them by name; the printed numbers above are the ones to cite.

Run from the repository root (a checkout of `paper-repo` `dev`, where `results/` sits beside `figures/`): `python3 -I figures/src/<script>.py`. Widths are the printed widths (5.5 in, `\linewidth`, no rescaling); each script prints the smallest type size in the figure.

Printed sizes (5.5 in wide): Fig. 2 2.10 in, Fig. 3 2.00 in, Fig. 4 2.20 in, Fig. 5 2.20 in, Fig. 6 3.4 in, Fig. 7 2.14 in, Fig. 8 2.42 in; smallest text 7.5 pt.
