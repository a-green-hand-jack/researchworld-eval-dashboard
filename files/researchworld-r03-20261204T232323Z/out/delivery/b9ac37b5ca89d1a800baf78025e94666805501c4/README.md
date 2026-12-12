# Predicting Unmeasured Benchmark Scores from Whole-Task Probes

This study asks which whole tasks to run on a new model, how well the returned scores predict unqueried tasks, and whether a tested budget meets an absolute error tolerance. The primary replay uses archived MTEB embedding scores; a separate six-task Open LLM Leaderboard v2 replay checks generative scope.

- **Paper:** `paper.pdf` in the release bundle; [LaTeX source](paper/manuscript.tex).
- **Start here:** [install the environment, check the extracted bundle, and rebuild the PDF](paper/README.md).
- **Reproduce the experiments:** [environment, pinned data, commands, and per-case outputs](experiments/README.md). OLL scores are reconstructed locally from the pinned source.
- **Reproduce the figures and tables:** [display generators and input/output map](displays/README.md).
- **Reconstruct the grouping sensitivity:** [model-link evidence and mapping code](sources/lineage/README.md).

For a Git checkout, install Git LFS and run `git lfs pull` to retrieve the bulk outputs and mapping files before running the reproduction commands.
