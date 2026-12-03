# figtab-repo — figures and tables

Generators for the paper's figures and tables. Each script reads only the result files of `analysis` (`SCHEMA.md`), writes a vector PDF (or LaTeX table fragment) at the width it is placed at, and prints the files and settings it drew from.

- `figtab/venue.json`: text width and smallest type size (provisional until `venue` answers).
- `figtab/check_type.py FIG.pdf...`: fails if a rendered figure has type below the venue floor or exceeds the text width.
- `figtab/make_all.py RESULTS_DIR --root OUT`: builds every figure/table whose result files exist into `OUT/figures`, `OUT/tables` and writes `figures/manifest.json` (figure -> script -> inputs). The delivered copies live in `paper-repo`'s `figures/` and `tables/` (owned by this role there); nothing is delivered until `analysis` has real results.
- `figtab/fig1_...` (C1), `fig3_near_ties` (C2), `fig4_budget_doubling` (C3), `fig5_noise_floor` (C4), `fig6_diagnostics` (C5), `table1_verdicts`: one script each; each prints the input files and settings it drew from. Fig 2, Table 2, Table 3 and the appendix sweeps follow when their result files exist.
- `tests/make_fixture.py OUTDIR`: layout-only random input in a scratch dir; never a result and never delivered.

Status: Fig 2 and the pilot-cost table are delivered from analysis's real files. Fig 5 and the accuracy table read analysis's E3 column names; Fig 1, 3, 4, 6 and Tables 1-3 are written against the proposed schema and layout-checked on a synthetic fixture (never delivered; all type >= 7 pt at placed width). They are delivered when analysis's real result files exist.
