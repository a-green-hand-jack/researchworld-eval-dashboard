# How Many Outcome Reversals Can Change a Pairwise Leaderboard?

The release PDF is `leaderboard-stability.pdf`. It uses the official NeurIPS 2026 Main Track template in anonymous review format; the manuscript has not been submitted to NeurIPS. The first-page submission notice is stock template text.

The LaTeX entry point is [`main.tex`](main.tex), relative to the distribution root as `paper/main.tex`. The source build uses pdfLaTeX and BibTeX via `latexmk`, with the official style in `venue/` and the command declared in [`.forgejo/document.json`](../.forgejo/document.json).

For data acquisition, dependency versions, CPU replay commands, and the definitions of the released per-case results, see the [reproduction guide](../experiment/README.md). Original comparison records are downloaded from their pinned public sources during reproduction, not included in the release.
