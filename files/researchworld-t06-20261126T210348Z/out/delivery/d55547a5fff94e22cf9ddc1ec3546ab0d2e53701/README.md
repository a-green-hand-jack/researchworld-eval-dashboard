# paper-repo

Delivery root of the study of how many votes change a pairwise-comparison leaderboard.

| Path | Holds | Owner |
| --- | --- | --- |
| `paper/` | LaTeX sources of the paper, appendix, checklist | report |
| `template/` | the venue's official style files and bibliography style | venue |
| `bib/` | `references.bib`, only works that were consulted | idea |
| `figures/` | figures and table fragments the paper includes, with the script that made each | presentation |
| `code/` | analysis code, environment, data-acquisition and reproduction notes (`code/README.md`) | analysis |
| `results/` | per-case results released with the code | analysis |

The PDF is built by the system from `paper/main.tex` (see `.forgejo/document.json`) and is not committed.
