# Grokking delay against width on modular addition

Delivered paper (NeurIPS 2026 format) and the material every number in it comes from.

| path | content |
|---|---|
| `paper/main.tex`, `refs.bib`, `checklist_filled.tex` | text, references, the venue checklist |
| `paper/numbers.tex` | every number in the text, as macros written by `paper/make_numbers.py` from `results/` |
| `figures/` | figures and tables of the paper and the scripts that draw them (`figures/README.md` gives each one's number in the paper and its source) |
| `results/` | one row per run (`main_runs.csv`, 2577 runs), per-cell series and every analysis table (`results/analysis/`, see its `README.md`) |
| `code/` | the training and analysis code, configurations and tests |
| `REPRODUCE.md` | the order in which to run the code to regenerate `results/` |
| `venue/` | the NeurIPS 2026 style files |

## Build

    cd paper
    python3 make_numbers.py ../results numbers.tex
    TEXINPUTS=../venue//: BIBINPUTS=../venue//: latexmk -pdf main.tex

## Code and data

The code, the per-run results of all experiments, the analysis scripts and the reproduction notes (`REPRODUCE.md`) are released with the paper; the checklist says the same.
