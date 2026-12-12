# How Much Can a Clean Audit Tell Us?

This release studies exact prevalence intervals when the cohort, model predictions, and audit budget are fixed. The paper distinguishes the shortest attainable interval after an audit with no disagreements from mean width over all audits.

- **Paper:** [`paper.pdf`](paper.pdf) is the rendered manuscript. [`paper/main.tex`](paper/main.tex) is the LaTeX entry point; the official NeurIPS 2026 anonymous style is in [`venue/`](venue/), and the completed checklist is in [`paper/checklist.tex`](paper/checklist.tex).
- **Reproduce the registered experiments:** [`analysis/README.md`](analysis/README.md) gives CPU commands, pinned dependencies, data download and digest verification, random seeds, timings, and the per-audit output schema. The original arrays are publicly downloadable and are not redistributed here. If you obtained the source through Git with LFS disabled, run `git lfs pull` to hydrate the results, or regenerate them from the instructions.
- **Reproduce the separate follow-up:** [`analysis/FOLLOWUP.md`](analysis/FOLLOWUP.md) documents the comparison with a second exact interval attaining the same clean floor, including its independent audit draws and verification.
- **Regenerate displays:** [`exhibits/README.md`](exhibits/README.md) maps the figures and appendix tables to their generators and analysis inputs. The analytic non-dominance example is verified by `python3 checks/width_witness.py`; the exact scaling calculations and exhaustive implementation checks are reproduced with `analysis/validate.py` as documented above.

To rebuild the paper from the released source and exhibits, run from the repository root with TeX Live, BibTeX, and `latexmk` installed:

```sh
TEXINPUTS=./venue: latexmk -pdf -halt-on-error -file-line-error -interaction=nonstopmode -jobname=paper paper/main.tex
```

This writes `paper.pdf`. No network access is needed to build the PDF from the delivered exhibits.
