# figures/

Figures (`F*.pdf`, vector, fonts embedded, drawn at the printed width: 5.5 in = `\linewidth`, so include
with `width=\linewidth`, never rescale) and tables (`T*.tex`, `tabular` fragments: booktabs, no vertical
rules; wrap in `table` with `\footnotesize` and `\setlength\tabcolsep{3pt}`). `CAPTIONS.md` says what each
shows, the conditions it holds under and its size.

Regenerate all: `python3 -I figures/src/make_all.py` (reads only `results/`; `RESULTS_DIR` and
`FIGURES_OUT` override the paths). Requires numpy, pandas, matplotlib, and the font Liberation Serif
(falls back to DejaVu Serif if absent).

| output | script | reads |
|---|---|---|
| F1 | `src/make_f1.py` | `results/raw/{helm,ollb}_dedup_K20.csv.gz` |
| F2, FA_F2_helm, FA_F2_ollb | `src/make_f2.py` | same |
| F3 | `src/make_f3.py` | same + `results/verdict/*.json`; asserts equality with `results/tables/*_reachable.csv` |
| T3a, T3b | `src/make_t3.py` | `results/raw/*`, `results/verdict/*.json`; asserts the medians equal the verdict files' |
| F4 | `src/make_f4.py` | `results/h4a_*.csv.gz`, `h4b_*.csv.gz`, `h4_summary.json` |
| F6 | `src/make_f6.py` | `results/raw/*_dedup_K20.csv.gz`, `results/verdict/*_eps*_lite.json` |
| F7 | `src/make_f7.py` | `results/noise_*.csv.gz`, `spillover_ollb.csv.gz`, `spillover_summary.json` (asserts equality) |
| T3c | `src/make_t3.py` | `results/verdict/*_dedup_K20.json` (`size`) |
| T1, T2a, T2b, T4, T5 | `src/make_tables.py` | `validation_solvers.json`, `baselines_summary.json`, `h4_summary.json`, `verdict/*.json`, `tables/*_robustness.csv` (T1 is typeset definitions) |

Common: `src/style.py` (palette, sizes, one marker/colour per rule), `src/common.py` (paths, loaders),
`src/tex.py` (table helpers). Layout tests use scratch data outside this directory; nothing is drawn from
numbers typed by hand.
