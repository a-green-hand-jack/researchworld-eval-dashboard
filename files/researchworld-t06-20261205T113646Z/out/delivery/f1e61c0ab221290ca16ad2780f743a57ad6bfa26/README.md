# How Many Reversals Change a Leaderboard Order?

This package contains the anonymous NeurIPS 2026 manuscript and the CPU reproduction material for a fixed-schedule audit of Bradley–Terry ranks. It uses archived Arena-55k crowd judgments and paired archival MT-Bench human and GPT-4 judgments; no new votes or model judgments were collected.

- **Read:** `paper.pdf` in the release, including technical appendices and the completed checklist. The LaTeX entry point is [`manuscript/main.tex`](manuscript/main.tex), with the official style in `venue/`.
- **Reproduce:** [`reproduction/README.md`](reproduction/README.md) gives the pinned data retrieval, dependencies, seeds, CPU replay and verification commands. The data are downloaded separately; the repository does not bundle raw conversation archives. The [result guide](reproduction/RESULTS.md) explains the shipped per-case evidence, and [the literature-access record](literature/SOURCES.md) documents the consulted sources and the precautionary stop.
- **Regenerate displays:** [`displays/README.md`](displays/README.md) maps each figure and table to its input quantities and command. From a Git checkout use `git lfs pull` to obtain the cached per-case and draw artifacts first.

To compile the manuscript from the package root with TeX Live, BibTeX, and `latexmk`:

```sh
TEXINPUTS=./venue: latexmk -pdf -halt-on-error -interaction=nonstopmode -file-line-error -outdir=.build manuscript/main.tex
```

This writes `.build/main.pdf`. The release includes the system-built copy as `paper.pdf`.
