# figtab-repo

Generators for the paper's figures and tables (presentation role).

- `make/figstyle.py`: shared style (NeurIPS 2026 text width 5.5 in, text >= 7 pt, Type 42 fonts, Okabe-Ito + marker/line cues) and a size check that fails the build if text is below 7 pt or the figure is wider than 5.5 in.
- One script per float in `make/` (`figN_<name>.py`, `tabN_<name>.py`), each reading a file in `results/` of paper-repo and writing `figures/` or `tables/` there. `MANIFEST.md` lists, per float: claim, script, input file, output, placed size.
