# Delivery index

- `paper/`: LaTeX sources of the paper (NeurIPS 2026 template); the PDF is built by the system from `.forgejo/document.json`.
- `code/`: environment, data steps, seeds, commands, run times (`code/README.md`, written by the analysis role).
- `results/`: per-case results the paper's numbers come from.
- `figures/`, `tables/`: delivered figures and tables with the scripts that make them (`figures/README.md` says which script makes which).

## Paper item → script

Every number in the text and in the captions is a macro in `paper/numbers.tex`, written by `python3 -I paper/make_numbers.py results paper/numbers.tex` from `results/*.csv`. The figures and tables are made from `results/` by the scripts of `figures/code/` (`run_all.sh <results> <figures> <tables>`; the full map with inputs is `figures/README.md`).

| paper item | file | script (in `figures/code/`) |
|---|---|---|
| Fig. 1 | `figures/fig1_gap_formula.pdf` | `fig1_gap_formula.py` |
| Fig. 2 | `figures/fig2_benchmark_null.pdf` | `fig2_benchmark_null.py` |
| Fig. 3 | `figures/fig3_spectrum.pdf` | `fig3_spectrum.py` |
| Fig. 4 (appendix, capacity sweep) | `figures/figa_capacity.pdf` | `figa_capacity.py` |
| Fig. 5 (appendix, coverage map) | `figures/figa_coverage_map.pdf` | `figa_coverage_map.py` |
| Fig. 6 (appendix, labeled-data diagnostic) | `figures/figa_c5_negative.pdf` | `figa_c5_negative.py` |
| Fig. 7 (appendix, crossover) | `figures/fig4_crossover.pdf` | `fig4_crossover.py` |
| Table 1 | `tables/table1_audit.tex` | `table1_audit.py` |
| Table 2 (appendix, all learners of the audit) | `tables/table_a_e2_full.tex` | `table1_audit.py` |
| Table 3 (appendix, valid cells) | `tables/table2_finite_sample.tex` | `table2_finite_sample.py` |
| Table 4 (appendix, regression coefficient) | `tables/table_a_e8.tex` | `table_a_e8.py` |

The file names keep the numbers they had when `figtab-repo` delivered them (`fig4_crossover.pdf` is Fig. 7 of the paper; `figures/README.md` says which item each file is). The numbering above is that of the built paper.

The result files come from `code/` (`code/README.md`: which script makes which file, run times).

## Excluded material (task rule: the published paper on this question must not be searched, read or used)

Encounters recorded by the roles, as they reported them; none of the content below was read or used.

- `venue-repo`, while surveying accepted papers: a literature search returned the title and a snippet of about 300 characters of "Prediction-Powered Inference with Imputed Covariates and Nonuniform Sampling"; it was not opened and is not in the corpus. A title search returned "Doubly-Robust Self-Training" (NeurIPS 2023); a count-only text check found 4 mentions of "prediction-powered", none of its content was read, and the file was deleted. Neither is known to be the excluded paper. No paper on shortening PPI intervals at fixed labels, unlabeled data and predictor was searched for, opened or read by `venue-repo`.
- Other roles' encounters, if any, are added here when they report them.
