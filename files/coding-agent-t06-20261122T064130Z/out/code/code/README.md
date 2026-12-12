# Certified rank sensitivity of Bradley–Terry leaderboards — code and reproduction notes

Paper: `paper/main.pdf` (LaTeX: `paper/main.tex` + `sec_*.tex`, NeurIPS 2026 template `neurips_2026.sty`). Every number, table and figure of the paper is produced by the scripts listed in `MAP.md`.

## Layout
- `code/` – all code (`bt.py` BT fit and certified attacks, `analysis.py`, `run_board.py`/`run_all.py` grid, `aggregate.py`, `analyze_results.py`, `make_numbers.py`, `make_tables.py`, `make_figures.py`, `advantage.py`, `slack_check.py`, `board_stats.py`, `tests/`), `DESIGN.md` (design written before the grid), `MAP.md`, `get_data.sh`, `data_checksums.txt`, `make_all.sh`.
- `code_grid_snapshot/` – the exact copy of the code the grid was run from (its hash is the `code_rev` stored in every result file; see MAP.md for the two differences to `code/`).
- `results/boards/<board id>/` – per-leaderboard result CSVs and `meta.json` (code revision, configuration, seed scheme, board hash); `results/agg/` – aggregates and derived tables; `logs/` – grid log.
- Raw data are **not** included (`/work/data`, see below).

## Environment
Python 3.11.2, venv; numpy 2.4.6, scipy 1.17.1, pandas 3.1.1, matplotlib 3.11.2, pyarrow 26.0.1 (`requirements.txt`; `pymupdf` only for looking at rendered pages, not needed). CPU only. TeX Live 2022 `pdflatex` + `bibtex` for the paper (we compile without `hyperref`, which crashed this pdfTeX build with a link nesting error).

## Data
`bash code/get_data.sh` downloads all snapshots to `/work/data/<name>/` (override with `BT_DATA`) and verifies sha256 sums (`data_checksums.txt`; the Arena-55k, NBA and MT-Bench human sums equal those given in the task's data.md). Versions: Arena-55k commit 18c2983, Arena-140k 6322995, WebDev Arena 7c397e6, MT-Bench judgments f7d2896, potsawee LLM judges 638a7e3 (no licence declared; derived from the Kaggle LMSYS data), FiveThirtyEight NBA Elo 4c1ff5e. WebDev Arena data come with a dataset agreement; we only analysed them.

## Commands (run from `code/`; `python` = the venv's)
| step | command | output | measured time |
|---|---|---|---|
| tests | `python tests/test_closed_form.py > tests/out_closed_form.txt`; `python tests/test_bruteforce.py > tests/out_bruteforce.txt`; `python tests/test_bruteforce_hard.py > tests/out_bruteforce_hard.txt`; `python tests/test_null_synth.py > tests/out_null_synth.txt` | `tests/out_*.txt` | < 10 min total, one core |
| full grid, 262 boards | `python run_all.py --workers 4` | `results/boards/*` | 81 min wall (4 workers, shared 40-core host under load ≈ 45; 322 worker-minutes); largest boards (Arena-type, B=100) 13–21 min each, NBA seasons 1–3.5 min, subsample boards 0.6–7 s |
| one board | `python run_board.py <id> --B 100 --R 100 --S 200` | same | 1–21 min |
| everything after the grid | `./make_all.sh` | `results/agg/*`, `paper/numbers.tex`, `paper/tables/*`, `paper/figs/*` | ≈ 20 min (certificate-slack check, advantage runs and the independent L-BFGS verification dominate) |
| paper | in `paper/`: `pdflatex main; bibtex main; pdflatex main; pdflatex main` | `paper/main.pdf` | seconds |

Board ids: `arena55k, arena140k, webdev, arena6, mtb_human, mtb_gpt4, arena50k_human, arena50k_<judge>, nba_all, nba_<season>`, variants `@noties`, `@lam0.1`, `@home`, subsamples `<src>_n<size>_s<replicate>`.

## Seeds
All randomness: `numpy.random.SeedSequence([crc32(board_id), crc32(purpose), repetition])` with purposes `boot` (bootstrap), `split`, `random`, `advantage_<op>`; subsample boards use `SeedSequence([sum(ord(c) for c in source), n, replicate])`; the shuffled-label null and synthetic tests use fixed `default_rng` seeds in the test files. Re-running a board reproduces its CSVs.

## What was run and discarded (honest record)
- A first launch of the grid (`results/dev_*`, deleted) was stopped after ≈30 min: exact ties between early NBA teams violated an assertion in `bt.attack_pair`. The assertion was relaxed (a tied pair is attacked like any other), and the **whole** grid was re-run (`run_all_v2`); no result of the first launch is used.
- The first version of the shuffled-label null test did not symmetrise outcomes and gave a spurious positive τ; the test was corrected (see paper, Discussion and Appendix D).
- A split-half *top-1 agreement* statistic was computed (`split_half.csv`, column `top1_same`) but is not reported: it is dominated by an artefact for near-tied leaders (paper, Discussion).
- `nba_2015@home` appeared twice in the first grid definition (once with bootstrap, once without); it was re-run once with the bootstrap, and the duplicate was removed from `run_all.py`.
- Task-listed reading: item 8 of `starter_literature.md` (a 2025 paper on dropping preferences from LLM-ranking data) was **not** read, to keep the study independent of the task's reference publication. No page that cites or discusses it was knowingly accessed; nothing of that kind was encountered.

## Use of AI
The study was designed, coded, run and written by an AI agent (Claude, Anthropic) working autonomously; see the paper's Appendix F.
