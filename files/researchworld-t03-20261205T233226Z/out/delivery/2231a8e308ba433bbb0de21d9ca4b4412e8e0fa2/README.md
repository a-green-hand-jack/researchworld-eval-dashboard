# Is one SHAP run enough?

Delivered paper, code and results for a study of the single-run reliability of SHAP attributions on tabular models (target venue: NeurIPS 2026, main track).

## Layout

| Path | Contents |
|---|---|
| `paper/` | LaTeX sources of the paper (`main.tex`, `sections/`, `references.bib`, filled venue checklist) |
| `template/` | NeurIPS 2026 style kit and venue requirements, unmodified |
| `code/` | Analysis code and `REPRODUCE.md` (versions, data steps, seeds, commands, runtimes, which script makes which table and figure) |
| `results/` | Result files the paper's numbers are read from, with per-case files |
| `figures/` | Figure and table sources and rendered outputs |

The PDF is built from `paper/main.tex` by `.forgejo/document.json`; the system publishes it on the `document` branch.

## Reproducing

Start from `code/REPRODUCE.md`. Every number in the paper is read from a file in `results/`; each figure and table is made by the script `code/REPRODUCE.md` names for it.

## Material not used

The objective withholds one paper from the study. No role has read it. Any accidental contact is recorded here: none so far.
