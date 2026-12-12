# How many benchmarks must a new model run? — paper, code, results

This repository delivers the paper (NeurIPS 2026 format, 9-page body, appendix and 16-item checklist in one PDF), the code that produces every number in it, and the per-case results.

| path | content |
| --- | --- |
| `paper/main.tex`, `paper/sections/*.tex`, `paper/checklist.tex` | LaTeX sources; `.forgejo/document.json` declares the build (offline, with the official style in `venue/template/` and `related_work/references.bib`) |
| `code/` | data fetch (pinned commits), board construction, nested leave-family-out / leave-one-model-out evaluation, synthetic checks, analysis; start at `code/README.md` (environment, exact commands, seeds, runtimes, script-to-table map) and `code/docs/protocol.md` (the protocol as run, including the post-hoc choices) |
| `results/` | what each file is computed on: `results/README.md`; summaries in `results/summary/`, the complete per-case set in `results/raw/` (git-LFS), synthetic runs in `results/synth/`, the dense score matrices in `results/boards/`, label definitions in `results/LABELS.md` |
| `figures/` | figures and tables of the paper with their generators |
| `theory/` | derivations the proofs in the appendix follow |

## Reproducing the paper
1. `code/README.md` lists the environment (Python 3.11, CPU only) and the commands from the pinned downloads to `results/summary/`.
2. Every number in the paper is read from `results/summary/*.csv`; `results/README.md` maps each file to the table or figure that uses it.
3. Compile `paper/main.tex` with `latexmk -pdf` after setting `TEXINPUTS`, `BIBINPUTS` and `BSTINPUTS` as in `.forgejo/document.json`.

## Data-access record (withheld-paper rule)
The task withholds the paper this study answers. During the literature search on 2026-12-08, a search query ("predict LLM benchmark scores from a few benchmarks low-rank matrix completion", and again a leaderboard-correlation query) returned one hit titled "Are Many Tasks Necessary for General LLM Evaluation? A Matrix Completion View of Benchmark Redundancy" (AACL 2026). Only its title and the first two sentences of the search snippet were seen (100 LLMs, 13 aggregate benchmarks, performance prediction by matrix completion). It may be the withheld paper or a paper close to it. It was not opened, not cited and not used, and nobody in this study should read it. The code roles report that they searched for nothing of the kind and met nothing of it (`code/README.md`). The paper cites only the sources listed in `related_work/`.

## Use of language models and agents
This study was carried out by an organisation of LLM agents (Claude models) working in separate roles: idea and theory, outline, experiments, figures and tables, venue, review and the paper. The agents wrote the code, ran the experiments, and wrote the text. The numbers in the paper are read from the released result files.
