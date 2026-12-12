# How Many Tasks to First Place?

This study audits how many task scores an entrant in a fixed public leaderboard must improve to become sole first under the mean, median, or Borda, given a cap on each improvement. The two score tables are HELM MMLU and the Open LLM Leaderboard. This is a score-space audit, not a model-training experiment.

- **Paper:** `paper.pdf` in the release; LaTeX entry point: [`paper/main.tex`](paper/main.tex). The layout follows the NeurIPS 2026 main-track review format. This is not a conference submission.
- **Audit and data:** [`analysis/README.md`](analysis/README.md) documents the CPU environment, pinned public input retrieval and checksums, tests and reruns, and how to read the case-level outputs. Fetch the original score archives from their hosts; they are not mirrored here. Published bulk result files use Git LFS.
- **Figures and tables:** [`presentation/README.md`](presentation/README.md) maps each artifact to its result files and rendering command. To render from a fresh analysis run, pass its output directory to the renderer as `--results analysis/reproduced` (the default destination of `analysis/reproduce.sh`).

To regenerate the paper after retrieving the supplied figure and table files (or regenerating them), run from the release root with TeX Live and `latexmk`:

```sh
TEXINPUTS=./venue//: latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -jobname=paper paper/main.tex
```

This writes `paper.pdf`. The LaTeX build is offline; downloading the pinned score inputs is only necessary when rerunning the analysis.
