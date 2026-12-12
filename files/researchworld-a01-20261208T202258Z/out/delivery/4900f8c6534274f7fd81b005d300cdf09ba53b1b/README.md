# Delivery root

- `paper/` — LaTeX sources of the paper (main text, appendix); the PDF is built by the system, never committed.
- `venue/` — the venue's official template, style files and checklist sources (venue role).
- `figures/` — delivered figures and tables as the paper includes them, with the scripts that render them from `results/` (presentation role).
- `code/` — all analysis code, environment, data-acquisition steps and reproduction instructions (`code/README.md`) (analysis role).
- `results/` — per-case results every number in the paper comes from, with data checksums (analysis role).

## Paper item → script → results files

Numbers are those of the PDF. Figures and tables are rendered by `python3 -I figures/src/make_all.py`, which reads only `results/` (`figures/README.md`); the files in `results/` are produced by the scripts in `code/` (run commands, outputs and run times in `code/README.md`). The figure and table handles of `figures/` are given in the first column after the number.

| Paper item | handle | rendered by | reads in `results/` | produced by (`code/`) |
|---|---|---|---|---|
| Figure 1 | F1 | `figures/src/make_f1.py` | `raw/{helm,ollb}_dedup_K20.csv.gz` | `run_main.py` |
| Figure 2 | F2 | `figures/src/make_f2.py` | same | `run_main.py` |
| Figure 3 | F3 | `figures/src/make_f3.py` | same, `verdict/*.json`, `tables/*_reachable.csv` | `run_main.py`, `analyze_main.py`, `analyze_robustness.py` |
| Figure 4 | F4 | `figures/src/make_f4.py` | `h4a_{helm,ollb}.csv.gz`, `h4b_ollb.csv.gz`, `h4_summary.json` (the HELM sub-board file `h4b_helm.csv.gz` is absent) | `h4.py` (`run_h4.sh`), `analyze_h4.py` |
| Figure 5 | F7 | `figures/src/make_f7.py` | `noise_{helm,ollb}.csv.gz`, `spillover_ollb.csv.gz`, `spillover_summary.json` | `noise.py`, `analyze_noise.py`, `spillover.py` |
| Figure 6 | F6 | `figures/src/make_f6.py` | `raw/*_dedup_K20.csv.gz`, `verdict/*_eps*_lite.json` | `run_main.py` (also `LITE=1`, `run_sens.sh`), `analyze_main.py` |
| Figure 7 | FA_F2_helm | `figures/src/make_f2.py` | `raw/helm_dedup_K20.csv.gz` | `run_main.py` |
| Figure 8 | FA_F2_ollb | `figures/src/make_f2.py` | `raw/ollb_dedup_K20.csv.gz` | `run_main.py` |
| Table 1 | T3a | `figures/src/make_t3.py` | `raw/*`, `verdict/*.json` | `run_main.py`, `analyze_main.py` |
| Table 2 | T3b | `figures/src/make_t3.py` | same | `run_main.py`, `analyze_main.py` |
| Table 3 | T1 | `figures/src/make_tables.py` | none: typeset by hand from the definitions in `code/README.md` and `code/solvers.py`; contains no results | — |
| Table 4 | T2a | `figures/src/make_tables.py` | `validation_solvers.json` | `validate_solvers.py` |
| Table 5 | T2b | `figures/src/make_tables.py` | `baselines_summary.json` | `baselines.py`, `analyze_baselines.py` |
| Table 6 | T3c | `figures/src/make_t3.py` | `verdict/*_dedup_K20.json` | `run_main.py`, `analyze_main.py` |
| Table 7 | T4 | `figures/src/make_tables.py` | `h4_summary.json` | `h4.py`, `analyze_h4.py` |
| Table 8 | T5 | `figures/src/make_tables.py` | `verdict/*.json`, `tables/*_robustness.csv` | `run_main.py`, `run_sens.sh`, `analyze_main.py`, `analyze_robustness.py` |

The paper's other numbers are read from the same files: the data checksums and board facts from `data_manifest.json` and `e0_sanity.json`, the generator check from `synthetic_check_{helm,ollb}.json`, the sensitivity and verdict statistics from `verdict/*.json`.
