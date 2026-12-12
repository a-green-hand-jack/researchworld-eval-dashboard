# Manifest of `results/` (script that makes each file; what it is computed on)
Definitions and pass criteria: `prereg.md`; departures: `deviations.md`; run order and commands: `../REPRODUCE.md`; column meanings of `tables/`: `tables/README.md`.

| file | script | what it is |
| --- | --- | --- |
| `prereg.md`, `deviations.md`, `margin.md`, `margin.json` | by hand / `margin.py` | pre-registration; deviations; equivalence margin from the pilot boards (recorded before the test run) |
| `q0_synth_a_<seed>.json`, `q0_synth_b_3.json` | `q0_synthetic.py` | SYNTHETIC checks (never study results): S-a 6-item boards with exact minima; S-b controlled-design decomposition |
| `q0_exact_{arena,mtbench}_5.json` | `q0_exact_real.py` | random 80-200-vote subsamples of the real data; exact minimum by enumeration where the witness <= 6 |
| `q0_summary.md/.json` | `q0_summary.py` | digest of the pre-registered Q0 pass criteria and first-order vs refit on the real boards |
| `main_arena.csv`, `main_mtbench.csv`, `main_judges_*.csv` (+ `_rep.npz`) | `main_boards.py` | per-board, per-conclusion results (Arena-55k; MT-Bench; Arena-55k judged by 17 LLM judges, paired variants); `_rep.npz` = 300 naive-bootstrap draws of the first-order quantities for rank-defined conclusions |
| `q3_{pilot,test}_boards.csv` (+ `_rep.npz`) | `q3_boards.py` | replicate boards: NBA seasons (pilot 1947-79, test 1980-2015), Arena chunks M30 and B5 (half A pilot, half B test) |
| `q3_test.json/.md` | `q3_test.py` | the pre-stated contrast Arena-M30 minus NBA with verdicts, plus sensitivity analyses |
| `witness_ci_{arena,mtbench}.csv` | `witness_ci.py` | greedy witness on 300 naive resamples (rank-defined conclusions) |
| `paired_*.csv(.gz)` | `paired_ci.py` | paired vote-level bootstrap of the decomposition on identical votes (human vs judge) |
| `q5_{arena,mtbench}_{davidson,winrate}.csv` | `q5_aggregators.py` | flip budgets under Davidson and win-rate aggregation (own-ranking conclusions) |
| `SUMMARY.md` | `summary.py` | digest of the main numbers, each read from `tables/` |
| `tier2_add_*.csv` | `tier2_add.py` | addition budgets (offline, logged pairs only) next to removal budgets |
| `tables/*.csv`, `tables/README.md` | `build_tables.py` | tidy tables read by the figures and tables of the paper |

Data files are tracked with Git LFS (`.gitattributes`). Raw datasets are not part of the delivery.
