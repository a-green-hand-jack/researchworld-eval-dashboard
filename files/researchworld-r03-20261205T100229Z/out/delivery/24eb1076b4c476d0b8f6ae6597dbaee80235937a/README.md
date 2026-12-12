# Which Benchmarks Should We Run to Predict the Rest?

This study asks which whole benchmarks to run on a new model and how accurately their scores predict its scores on the benchmarks left unrun. It treats the MTEB embedding and Open LLM Leaderboard generative-model snapshots as separate studies.

| Path | Contents |
| --- | --- |
| `build/main.pdf` | Rendered paper in the version archive |
| [`manuscript/main.tex`](manuscript/main.tex), `related/`, `venue/` | LaTeX sources, references and the NeurIPS 2026 template |
| [`analysis/README.md`](analysis/README.md) | CPU reproduction: pinned inputs, environment, seeds, commands, runtimes, per-case archive and failed runs |
| [`displays/README.md`](displays/README.md) | Display generation and mapping from figures and tables to the evaluated results |

For LaTeX-only reproduction with the delivered figures and tables, use the offline command in [`.forgejo/document.json`](.forgejo/document.json) from the repository root (TeX Live with `latexmk` and BibTeX).

See the [literature access log](related/literature-access-log.md) for the exact sources consulted and the conservative incidental-exposure record.