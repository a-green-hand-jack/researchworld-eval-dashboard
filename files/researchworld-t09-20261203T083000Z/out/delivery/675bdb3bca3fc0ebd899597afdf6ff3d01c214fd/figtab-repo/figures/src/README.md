# figs/ — generators for the paper's figures and tables

Each script reads `results/summary/<exp>_cells.csv` / `results/<exp>.parquet` (override the directory with
`GATE_RESULTS=<dir>`) and writes into `figures/` (`F<k>_<slug>.pdf`, `figures/tables/T<k>_<slug>.tex`).
`common.py` holds the shared style (NeurIPS 5.5in width, >=7pt text, Okabe-Ito colours, one colour+marker per
estimator). Outputs are produced only from delivered results; nothing is committed as a figure until real data exist.
