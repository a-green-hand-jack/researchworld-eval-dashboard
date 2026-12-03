# figures/: delivered figures and tables, and the scripts that render them

Naming (agreed with `paper-repo`): figures `fig<N>_<slug>.pdf` (vector, text embedded as
TrueType, drawn at final print width), tables `tab<N>_<slug>.tex` (booktabs `tabular`
fragment, no float wrapper; caption and label are added in `paper/`). Numbering follows
`Outline` §4 of `story-repo`; a renumbering there renames the files and is announced.

Render: `python3 figures/make_<slug>.py` reads one result file under `code/` (stated at the
top of each script and in the table below) and writes the float next to the script.
No script types a number; every plotted/printed value comes from the result file.
`figures/style.py` holds the shared geometry, the type-size check and the method→look map.
`figures/NOTES.md` lists, per float, the result file and the numbers a sentence may quote.

| float (Outline v4) | claim | input (under `code/`) | script | status |
|---|---|---|---|---|
| Table 1 headroom (population ceiling) | C2 | headroom screen | `make_tab1_headroom.py` | delivered (`tab1_headroom.tex`) |
| Fig. 1 ceiling and map: (a) formula vs measured, (b) width ratio vs D/E Var(Y\|S), real sets marked | C1, C2 | synthetic formula check; headroom screen + coverage/width | `make_fig1_ceiling_map.py` | delivered |
| Fig. 2 crossover: width ratio and coverage vs n | C3 | coverage/width | `make_fig2_crossover.py` | delivered |
| Table 2 real-data coverage/width | C2, C5 | coverage/width | `make_tab2_realdata.py` | delivered |
| Fig. 3 interval construction (covering methods) | C5 | coverage/width, oracle-alpha' | `make_fig3_intervals.py` | delivered |
| Table 1 block B: OLS (affine f and full (f,X) steps) and six non-atom quantile rows, population ceilings (E1b, Outline v8) | C2b | headroom screen, secondary | `make_tab1b_other.py` | delivered (`tab1b_other.tex`); gene_expression τ=.25 reads 0.839/0.680 after the kappa fix, marked ‡ (control variate constant, PPI++ = labeled-only) |
| Main-text real-pool mean figure (paper-repo#15 review M2): coverage and width ratio vs n over every non-finite-population E3 cell (f only, Wald, 4000 draws; 102 cells, 8 pools) | C3 | coverage/width | `make_fig_real_mean.py` | delivered (`fig_real_mean.pdf`, 396 x 156 pt, 8 pt floor; prints the caption counts) |
| Fig. 4 other estimands: width ratio and coverage vs n, E1b ceiling marked (Outline v8: non-atom quantile rows only) | C2b | E8 coverage/width | `make_fig4_other.py` | delivered (`fig4_other.pdf`, PPI++ coverage line dash-dotted in both estimands (legend matches caption), quantile coverage panels zoomed, v12, 393.1 x 275.1 pt, 8 pt floor; E8 file final, 4000 draws) |
| Appendix table: the quantile rows excluded at an atom of Y, with their E8 coverage range | C2b | `quantile_atoms.csv`, `coverage_secondary.csv`, E1b file | `make_tabA_atoms.py` | delivered (`tabA_atoms.tex`, 4000-draw E8 coverage of census_education and census_income τ=.25; E1b ratio marked † void) |
| Appendix Table 4: all 27 non-atom quantile E8 cells with isotonic, PPI++ and classical coverage beside the width ratio to PPI++ (paired CI), the same ratio with each interval read at the multiplier giving it .95 coverage of the pool quantile (same draws; bootstrap CI over draws; experiment-repo f224329, matched on the delivered interval's coverage; `--` for the 3 finite-population cells, which have no matched value) and the ratio of mean widths to classical; `*` = PPI++ coverage interval wholly above the isotonic one (2 cells: gene expression tau=.5, n=100 and 300, N/n=10), where the matched ratio is the check | C2b | `coverage_secondary.csv` (experiment-repo f224329, columns `matched_*`) | `make_tabA_quantiles.py` | delivered (`tabA_quantiles.tex`, 395.3 pt of 397.5 pt, `\tabcolsep` 2.5 pt) |
| Appendix Table 3: E6 ablation ladder, paired width ratio to PPI++ per rung and group; in-sample rungs by minimum coverage | C6iii | `ablation.csv` | `make_tabA_ablation.py` | delivered (`tabA_ablation.tex`, 361 pt, tabular only) |
| Appendix: n-sample diagnostic (single panel; Fig. 4 slot of Outline v4, moved by v5) | C4 | diagnostic | `make_fig4_diagnostic.py` | delivered as `fig4_diagnostic.pdf`; to be renamed `figA_diagnostic.pdf` when paper-repo switches the include |

Budget (venue-repo): 4 figures + 2 tables in the main text; appendix floats on request.

Conventions in every float (Outline §8): width-ratio axes carry the ratio-1 line and the
±2% equivalence band; coverage axes carry the nominal line and Monte Carlo intervals; a
cell whose coverage CI excludes the nominal level is drawn with an open marker / flagged
and never ranked; which of the two PPI++ versions is shown is in the legend; Table 1 is
the population ceiling, Fig. 5 the n-sample diagnostic, and the two are never mixed.
