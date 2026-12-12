# figures/: figure and table generators

Each output is made by the script of the same name from experiment-repo's result files (`results/`, data dictionary `results/README.md`); no number is typed by hand.
`usage: python3 -I figures/<script>.py [results_dir] [out]` (`fig5_real`: `results/real`; `fig1_regions` and `table1_methods` take their own arguments, see the docstring). Each script prints the numbers its caption draft quotes.

| paper label | output | script | reads | claim (Outline) |
|---|---|---|---|---|
| Fig. 1 | `fig2_coverage.pdf` | fig2_coverage.py | h1_pit_tests*.csv, tidy/cases_ties.parquet | C1 exact law, tie panel |
| Fig. 2 | `fig3_efficiency.pdf` | fig3_efficiency.py | contrasts_regime.csv, interaction_h2.csv, c5_deltaz.csv (delta_z bar) | C2 |
| Fig. 3 | `fig4_conditional.pdf` | fig4_conditional.py | tidy/slabs.parquet, h4_gap_contrasts.csv, h4_gap_rate.csv | C4 |
| Fig. 4 | `fig5_real.pdf` | fig5_real.py | real/real_summary.csv, real_contrasts.csv, real_lattice_fraction.csv | C8 |
| Fig. 5 (App. A) | `fig1_regions.pdf` | fig1_regions.py | fig1_regions.csv | scores as regions on the K=3 simplex |
| Fig. 6 (App. E) | `figA1_leak.pdf` | figA1_leak.py | c5_leak.csv | C5a |
| Fig. 7 | `figA2_zero_floor.pdf` | figA2_zero_floor.py | c5_deltaz.csv, c5_deltaz_interaction.csv | C5b |
| Fig. 8 | `figA3_nominal.pdf` | figA3_nominal.py | c6_cells.csv, c6_dial_slopes.csv | C6 |
| Fig. 9 | `fig6_rule.pdf` | fig6_rule.py | c7_*.csv | C7 |
| Tables 1-4 (App. B) | `paper/theory_tables.tex` | `paper/make_theory_tables.py` (report's, not in figures/) | see that script | theory checks (P1-P3) |
| Table 5 (App. D) | `table1_methods.tex` | table1_methods.py | code catalogue (compconf), tidy/cases.parquet, real/, k3_baselines_cells.csv | methods compared |
| Table 6 | `table2_measures.tex` | table2_measures.py | contrasts_regime.csv, reversals.csv | C3 |
| Table 7 | `tableA_sensitivity.tex` | table2_measures.py (second table of the same run) | contrasts_regime.csv | C3, other margins |
| Table 8 | `table3_rule.tex` | table3_rule.py | c7_*.csv | C7 |
| Table 9 | `tableA_mixw.tex` | tableA_mixw.py | mixw_slopes.csv, mixw_blend.csv | MIX component check; label `tab:mixw` |
| Table 10 | `tableA_baselines.tex` | tableA_baselines.py | k3_baselines_cells.csv, k3_baselines_paired.csv, k3_baselines_counts.csv | K=3 baselines (ellipsoid, boxes, CQR) vs the balls; label `tab:k3base` |

The file names keep the early numbering (`fig1_regions` is paper Fig. 5, `fig6_rule` is Fig. 9, `table1_methods` is Table 5, ...); the first column is what the paper prints, as built at paper-repo main 2e2e16c.

Caption drafts: `figN_*.caption.txt` (what is plotted, what each script prints, what is left open for the text); table captions are inside the `.tex`. Computed after the main grid (C5-C7): said in each caption.
Results version: experiment-repo `main` 271daeb (`real_lattice_*.csv` and the K=3 baseline and MIX files are from 271daeb and 3201174; the other results files are unchanged since 4c249f4) (data_checksums in `results/data_checksums.txt`).

Print widths (included with no scaling, `\includegraphics[width=<w>\linewidth]`; paper numbering): Figs. 2, 3, 4 are drawn at 4.62 in (0.84 of the text width, 7.5 pt labels, 7 pt sub/superscripts); Figs. 1, 5, 6, 7, 8, 9 at 5.5 in (1.0), 8 pt labels, 7 pt sub/superscripts. All text is >= 7 pt at those widths (venue floor). Heights: Fig. 1 2.6 in, Fig. 2 3.45, Fig. 3 3.86, Fig. 4 3.3; appendix Fig. 5 2.75, Fig. 9 4.0, Fig. 6 2.5, Fig. 7 4.3, Fig. 8 3.1.
