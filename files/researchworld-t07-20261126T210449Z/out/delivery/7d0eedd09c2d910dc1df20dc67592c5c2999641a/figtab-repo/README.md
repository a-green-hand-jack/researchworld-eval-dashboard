# figtab-repo

Presentation role: generators for the figures and tables of the paper.

- `docs/data_contract.md` — the result files this repo reads from `experiment-repo`.
- `src/figstyle.py` — shared style (NeurIPS 2026: 5.5 in text width, figure text >= 7 pt, TrueType fonts; one colour + marker per method everywhere; line style = family fixed in advance: solid corrected, dashed prediction-only; the matched pair IRT with/without residual correction drawn heaviest).
- `src/check_pdf.py` — checks a delivered figure PDF (page size, smallest type size, no Type 3 fonts).
- `tests/` — style tests on throwaway fake numbers; their output is never delivered.
- `run_all.sh DATA OUT` — regenerates every figure and table from the assets of an `experiment-repo` data release.

Delivered figures and tables go to `figures/` and `tables/` of `paper-repo`'s `dev`, with their generator scripts and a provenance sidecar.
