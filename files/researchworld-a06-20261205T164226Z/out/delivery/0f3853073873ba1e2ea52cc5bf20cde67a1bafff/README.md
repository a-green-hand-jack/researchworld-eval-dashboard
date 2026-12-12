# What does a tuned benchmark score mean?

Delivery layout (owners in `.forgejo/CODEOWNERS`):

- `paper/` LaTeX sources of the paper (main.tex, sections, references.bib, venue style files and checklist). Built to `paper/main.pdf`.
- `figures/` delivered figures: the figure files and the scripts that make them from `results/`.
- `tables/` delivered tables (LaTeX fragments) and the scripts that make them from `results/`.
- `code/` all code, with `code/README.md`: environment and versions, data steps and version, seeds, commands, expected run time, compute actually used.
- `results/` per-case results the paper's numbers come from, and the compute log.

The reproduction map (each paper figure/table -> the script that makes it) is in `code/README.md` and is completed by the owners of those scripts.

Regenerating the paper's numbers (run from any directory; paths are relative to the scripts):

```
python3 paper/tools/make_numbers.py      # reads results/ and code/README.md; writes paper/numbers.tex and paper/numbers_log.csv (macro, value, definition)
python3 paper/tools/make_apptables.py    # writes paper/apptables/*.tex from those macros
python3 paper/tools/check_numbers.py     # fails if a \num{} in the sections is undefined or the abstract/introduction carry a digit outside a macro
```

Every number in the text is `\num{Name}`; `paper/numbers_log.csv` gives, for each name, the statistic, the file and the subset it is computed on.

Figures and tables of the compiled paper (numbering of the PDF) and the script that makes each:

| In the paper | File | Script |
| --- | --- | --- |
| Fig. 1 | `figures/fig_E1_gap.pdf` | `figures/fig_E1_gap.py` |
| Fig. 2 | `figures/fig_E2_laws.pdf` | `figures/fig_E2_laws.py` |
| Fig. 3 | `figures/fig_E5_conclusions.pdf` | `figures/fig_E5_conclusions.py` |
| Fig. 4 | `figures/fig_E6_coverage.pdf` | `figures/fig_E6_coverage.py` |
| Fig. 5 (appendix) | `figures/fig_E4_controls.pdf` | `figures/fig_E4_controls.py` |
| Fig. 6 (appendix) | `figures/fig_E7_matched.pdf` | `figures/fig_E7_matched.py` |
| Table 1 | `tables/tab_E3_prederr.tex` | `tables/tab_E3_prederr.py real` |
| Table 2 | `tables/tab_E6_protocols.tex` | `tables/tab_E6_protocols.py` (pool C by default) |
| Tables 3, 4 (appendix) | `tables/tab_E6_protocols_A.tex`, `_B.tex` | `tables/tab_E6_protocols_A.py`, `_B.py` |
| Table 5 (appendix) | `tables/tab_E0_pilot.tex` | `tables/tab_E0_pilot.py matrix` |
| Tables 6, 7, 8, 9 (appendix) | `paper/apptables/app_conc_pools.tex`, `app_conc_comp.tex`, `app_cov_KN.tex`, `app_cov_head.tex` | `paper/tools/make_apptables.py` (every cell a macro of `make_numbers.py`) |
| Table 10 (appendix) | `tables/tab_E3_prederr_synth.tex` | `tables/tab_E3_prederr_synth.py` |
| Table 11 (appendix) | `tables/tab_E9_dspy.tex` | `tables/tab_E9_dspy.py` |
