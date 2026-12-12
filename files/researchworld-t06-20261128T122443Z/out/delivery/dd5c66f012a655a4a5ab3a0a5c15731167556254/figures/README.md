# Figures and tables: how they are made

Every figure and table of the paper is drawn from `results/tables/*.csv` by the scripts in `figures/code/`; no number is typed by hand. The scripts read only those tables.

## Run (from the root of this repository)
```
python3 figures/code/make_figures.py --results . --out figures --prov figures/provenance   # about 9 s
python3 figures/code/make_tables.py  --results . --out tables  --prov figures/provenance   # about 4 s
```
`--only 1 4` on `make_figures.py` redraws only the named paper figures. Set `SOURCE_DATE_EPOCH` to a fixed value for byte-identical PDFs; without it only the PDF creation date differs. Outputs were checked against the delivered files: the six figure PDFs render pixel-identical and the five `.tex` tables are byte-identical.

Versions used: Python 3.11.2, matplotlib 3.11.2, pandas 3.0.6, NumPy 2.4.6. Serif text is Liberation Serif (STIX for mathematics); if it is not installed matplotlib falls back to STIXGeneral, which changes glyph widths slightly. All fonts are embedded as TrueType (`pdf.fonttype` 42), no Type 3.

## Map: paper item, file, inputs
Each output has a provenance record in `figures/provenance/<file>.json` with the paper item, the script, and the sha256 of each input table. The file names keep the numbering of the first outline, so they differ from the paper's numbers.

| Paper item | File | Script (function) | Input tables in `results/tables/` |
| --- | --- | --- | --- |
| Figure 1, validity of the budget | `figures/fig2_validity.pdf` | `make_figures.py` (`fig2`) | `validity` |
| Figure 2, reversal frequency against budget | `figures/fig1_reversal_vs_budget.pdf` | `make_figures.py` (`fig1`) | `results_main` |
| Figure 3, removal budgets by rank | `figures/fig3_flip_budgets.pdf` | `make_figures.py` (`fig3`) | `results_main` |
| Figure 4, decomposition and design test | `figures/fig4_decomposition_and_test.pdf` | `make_figures.py` (`fig4`) | `results_main`, `board_summary`, `design_test`, `replicates` |
| Figure 5, judge minus human | `figures/fig6_paired_contrasts.pdf` | `make_figures.py` (`fig6`) | `paired` |
| Figure 6, sensitivity (bootstrap SD, additions, aggregators) | `figures/fig7_bootstrap_sd.pdf` | `make_figures.py` (`fig7`) | `bootstrap_sd`, `aggregators`, `additions`, `results_main` |
| Table 1, datasets | `tables/table1_datasets.tex` | `make_tables.py` (`table1`) | `datasets` |
| Table 2, main results | `tables/table2_main_results.tex` | `make_tables.py` (`table2`) | `results_main` |
| Table 3, Arena-55k, all conclusions | `tables/tableA_arena55k.tex` | `make_tables.py` (`table_full`) | `results_main` |
| Table 4, MT-Bench, all conclusions | `tables/tableA_mtbench.tex` | `make_tables.py` (`table_full`) | `results_main` |
| Table 5, versions of the data | `tables/tableA_versions.tex` | `make_tables.py` (`table1`) | `datasets` |

`figures/CAPTIONS.md` says what each float shows and what to see in it (the paper's captions are the report's). `figures/code/style.py` holds the venue sizes (5.5 in wide, 8 pt minimum text) and the colour and marker of each dataset; `figures/code/common.py` the loading, provenance and PDF writing.
