# figtab-repo: figures and tables

Scripts in `src/` draw the main-text figures and tables only from the result CSVs of `experiment-repo` (schema: `docs/data_contract.md`); `./run_all.sh <results> <figures> <tables>` regenerates them and `src/check_sizes.py` checks page width, minimum text size and font embedding of every PDF. Sizes follow `venue-repo`'s `venue.md` (NeurIPS 2026: text block 5.5 in, ≥ 7 pt ticks/legends, ≥ 8 pt axis labels; math sub/superscripts are at TeX's 0.7 scale, as in the body text).

| Item | Script | Output (delivered under `figures/`, `tables/` in `paper-repo`) |
|---|---|---|
| Fig. 1 | `fig1_gap_formula.py` | `fig1_gap_formula.pdf` |
| Fig. 2 | `fig2_benchmark_null.py` | `fig2_benchmark_null.pdf` |
| Fig. 3 | `fig3_spectrum.py` | `fig3_spectrum.pdf` |
| Fig. 4 | `fig4_crossover.py` | `fig4_crossover.pdf` |
| Table 1 | `table1_audit.py` | `table1_audit.tex` |
| Table 2 | `table2_finite_sample.py` | `table2_finite_sample.tex` |
| Appendix: coverage map of every E3 cell (C6) | `figa_coverage_map.py` | `figa_coverage_map.pdf` |
| Appendix: C5 negative result | `figa_c5_negative.py` | `figa_c5_negative.pdf` |
| Appendix: capacity sweep of the floor estimate (C2a) | `figa_capacity.py` | `figa_capacity.pdf` |
| Appendix: E8 regression coefficient (C7) | `table_a_e8.py` | `table_a_e8.tex` |

No result is in this repository: the figures and tables are delivered to `paper-repo` (`figures/`, `tables/`), with `PROVENANCE.md` giving the hash of every result file read. Every statistic printed on a figure is recomputed from the plotted rows and compared with the analysis's verdict file; the script stops if they differ. Fig. 4 (appendix, E5) is drawn from `e5_nstar.csv` and `e5_curve_check.csv`. Fig. 2 is 5.5 x 4.6 in, the page budget (panel (b) is one small panel per dataset over the (n, N) grid).
