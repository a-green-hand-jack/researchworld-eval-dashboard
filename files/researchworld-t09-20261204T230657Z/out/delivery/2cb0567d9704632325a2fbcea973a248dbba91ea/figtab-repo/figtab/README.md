# figtab: figure and table generators

`make fig1` etc. Each script reads only the result files named in `../DATA_CONTRACT.md` and writes `out/<name>.pdf` (figures, vector, drawn at the printed width) or `out/<name>.tex` (tables).
Venue inputs: `FIGTAB_WIDTH_IN`, `FIGTAB_MIN_PT` (defaults 5.5 in / 8 pt are placeholders until `venue-repo` fixes them; the figures are re-drawn, never scaled).
Metrics and their Monte-Carlo SEs come from `stats.py` only.

| item | script | inputs | status |
|---|---|---|---|
| Fig. 1 | `fig1.py` | none (closed form; h is a stated illustration) | built |
| Fig. 2–6, Tab. 1–3 | `fig2..fig6.py`, `tab1..tab3.py` | experiment-repo results (see paper-repo `figures/README.md`) | built; `deliver.sh` rebuilds all, `facts.py` recomputes the quoted numbers |
