# Regenerating the figures and tables

Run from the root of the delivery (needs numpy, pandas, pyarrow, matplotlib; versions in `code/requirements.txt`):

    sh figures/scripts/make_all.sh results figures

Each generator reads only files in `results/`, fails on a missing input, and writes into `figures/`.

| Float | Command (RESULTS=`results`, OUT=`figures`) | Writes | Reads |
|---|---|---|---|
| Fig. 1 | `python3 -I figures/scripts/src/fig1_teaser.py results figures` | `fig1_teaser.pdf` | `runs.parquet`, `reference.parquet`, `instance_metrics.csv`, `attribute_names.csv` |
| Fig. 2 (top-3) | `python3 -I figures/scripts/src/fig2_budget_map.py results figures 3` | `fig2_budget_map_k3.pdf` | `cell_metrics.csv` |
| Fig. 2 (top-1, appendix) | `python3 -I figures/scripts/src/fig2_budget_map.py results figures 1` | `fig2_budget_map_k1.pdf` | same |
| Fig. 3 | `python3 -I figures/scripts/src/fig3_mechanism.py results figures` | `fig3_mechanism.pdf` | `instance_metrics.csv`, `cell_metrics.csv`, `budget_to_criterion.csv`, `datasets.csv` |
| Fig. 4 | `python3 -I figures/scripts/src/fig4_yardstick.py results figures` | `fig4_yardstick.pdf` | `yardstick_summary.csv`, `yardstick_ratio.csv`; not run (the yardstick was not run), `make_all.sh` skips it and says so |
| Fig. 5 | `python3 -I figures/scripts/src/fig5_diagnostic.py results figures` | `fig5_diagnostic.pdf` | `cell_metrics.csv`, `diagnostic_rows.csv`, `diagnostic_summary.csv`, `stopping.csv` |
| Table 2 (main text) | `python3 -I figures/scripts/src/tab2_main.py results figures` | `tables/table2_main.tex` | `cell_metrics.csv`, `verdicts.csv`, `datasets.csv` |
| Datasets table (appendix) | `python3 -I figures/scripts/src/tab1_data.py results figures` | `tables/table1_data.tex` | `datasets.csv` |

Regenerated PDFs differ from the committed ones only in the creation timestamp (rendered pages and text are identical).
