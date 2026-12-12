# Targeted Score Gains and First Place on Multi-Task Leaderboards

The paper measures the minimum score improvements, task breadth, and per-task gains required for a challenger to reach first place on two pinned public leaderboard snapshots. It does not train models or estimate the number of training examples or amount of compute required to realize a score change.

- [Manuscript source](manuscript/paper.tex) uses the official NeurIPS 2026 review style. The packaged PDF is `paper.pdf`.
- [Reproduce the analysis](analysis/README.md) for pinned dependencies, input retrieval and checksums, commands, and the schemas of the archived per-case results and witnesses. If working from a Git checkout, run `git lfs pull` to materialize bulk result files.
- [Regenerate the figures and tables](displays/README.md) for the display commands and each figure or table's source and generator.

The input archives are public; the package does not republish their original score files. The acquisition code retrieves and verifies the same source versions documented in the analysis instructions.

To typeset the manuscript from the delivery root using TeX Live, `latexmk`, and BibTeX:

```sh
mkdir -p .paper-build
TEXINPUTS="$PWD/venue:$PWD:" BIBINPUTS="$PWD:" \
  latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error \
  -outdir=.paper-build manuscript/paper.tex
```

This produces `.paper-build/paper.pdf` without network access.
