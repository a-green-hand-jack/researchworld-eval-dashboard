# Code, data and reproduction notes (analysis)

Delivered as `code/` of the paper repository. Start with `REPRODUCE.md` (environment, seeds, commands, wall-clock, data rebuild), then:

- `src/`: factor-analysis fit and inference (`fa.py`, `infer.py`), selectors (`bselect.py`), closed-form forecasts (`theory.py`), protocol and settings, data builders.
- `exp/`: one driver per experiment (`run_cv.py` and `loop.sh` for the cross-fits; `e1_synth.py`, `e6_shift.py`, `e8_sweep.py`, `e_opt.py`, `e_h3*.py`, `e_fixedtarget.sh`, `e_psi_calib.py`) and `analyze_*.py` for the tests; `export_figtab.py` writes `figdata/`.
- `tests/test_closed_forms.py`: closed forms against direct Gaussian conditioning and brute force.
- `data/`: derived score matrices and `SOURCES.md` (provenance, pinned versions, licence status).
- `results/`: summaries (csv/json/log) of every run; raw per-fold records are regenerated (see `REPRODUCE.md`).
- `figdata/`: the result files the figures and tables read (schema in `figdata/README.md`).
- `PRIMARY_COMPARISONS.md`: the comparison family fixed before the confirmatory runs, with the post-pilot additions labelled.
- `requirements.lock`: pinned packages.

Script to paper item: `exp/export_figtab.py` turns `results/` into `figdata/*.csv`; `figtab/<script>` of the paper repository draws each figure and table from `figdata/` (map in the paper repository README).
All scripts are run from this directory as `python3 -I <script> ...`.
