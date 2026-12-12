# Reproduction notes (analysis)

Everything here is CPU-only Python. Environment: Python 3.11.2; `code/requirements.txt` (numpy 2.4.6, scipy 1.17.1, pandas 3.0.6, pyarrow 26.0.0, torch 2.14.1 CPU for the Davidson aggregator only). Run from the root of the delivery
(the directory holding `code/` and `results/`) as `python3 -I code/scripts/<script>.py ...`. Raw data are read from `$DATA_DIR` (default `/hutian/data`) and are **not shipped**.

## Data (fixed revisions; checksums of the files used)
| files in `$DATA_DIR` | source | licence as stated by the source | sha256 |
| --- | --- | --- | --- |
| `arena55k/train.csv` | HF `lmarena-ai/arena-human-preference-55k` @ `18c298340948c0e7f7727399fd459cca6ce0ca6f` | apache-2.0 (dataset card) | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| `mtbench/human.parquet`, `gpt4_pair.parquet` | HF `lmsys/mt_bench_human_judgments` @ `f7d2896d2cc5d80f8b55c2bbc722613555233c25` | cc-by-4.0 (dataset card) | human `4877bc46...5769`; gpt4_pair `57068327...0e71` (LFS oid of the file) |
| `judges/prob-avg/*.jsonl` (17 judges) | HF `potsawee/chatbot-arena-llm-judges` @ `638a7e3be3078e55d2eb0b789d34749747822c49`, folder `llm-judges-prob-avg/` | **none stated** (README says the data derive from the Kaggle LMSYS competition train set) | `judges/prob-avg.sha256` written at download |
| `nba/nbaallelo.csv` | GitHub `fivethirtyeight/data` @ `4c1ff5e3aef1816ae04af63218015066e186c147`, `nba-elo/` | CC BY 4.0 (repository licence file) | `d46ed354...e616bc` |

Download: `curl -fsSL https://huggingface.co/datasets/<repo>/resolve/<commit>/<path>`; `raw.githubusercontent.com/fivethirtyeight/data/<commit>/nba-elo/nbaallelo.csv`.
Not used: WebDev Arena (dataset licence agreement attached) and Arena-140k (tier 2, not run). We use only the order-averaged verdict probabilities of the judge files, taken as an input to analysis, and redistribute no raw data and no prompts.
**No new human data were collected and no human participants were involved**; every vote analysed is a logged vote of the datasets above.

## Layout
`code/bt.py` Bradley-Terry engine; `code/data.py` loaders; `code/flip.py` flip-budget searchers; `code/analysis.py` per-board analysis; `code/scripts/*.py` one script per experiment;
`results/` outputs (`results/MANIFEST.md` maps each file to its script and says what it is; `results/tables/README.md` defines every column of the tidy tables the figures and tables are drawn from); `results/prereg.md` the pre-registered definitions and pass criteria; `results/deviations.md` every departure.

## Commands, in order (all seeds are fixed in the scripts: integers, or CRC32 of the board label; Arena split seed 20261128)
1. Validity (synthetic and small real instances): `q0_synthetic.py a 1 150`, `a 2 150`, `b 3`; `q0_exact_real.py arena 5 120`, `q0_exact_real.py mtbench 5 120`; then `q0_summary.py`.
2. Q3 pilot -> margin -> test: `q3_boards.py pilot`; `margin.py` (writes `results/margin.json`, committed before the next step); `q3_boards.py test`; `q3_test.py`.
3. Main boards: `main_boards.py arena`, `main_boards.py mtbench`, `main_boards.py judges <j0> <j1>` for the 17 judges (we ran 0-1, 1-3, 3-5, 5-7, 7-9, 9-17 as separate processes; the judge ranges are independent and the outputs are concatenated by `build_tables.py`).
4. Bootstrap intervals: `witness_ci.py arena 300`, `witness_ci.py mtbench 300`; paired contrasts: `paired_ci.py arena <j0> <j1> 1000` (0-6, 6-12, 12-17; writes `results/paired_arena_<j0>_<j1>.csv.gz`, gzipped and written with 7 significant digits to keep the delivery under the 100 MB limit; the whole `code/ results/ REPRODUCE.md` tree zips to about 50 MB), `paired_ci.py mtbench 500`.
5. Tier 2 additions: `tier2_add.py arena|mtbench|nba|m30`. Aggregators (Davidson, win rate; Arena-55k and MT-Bench human boards only): `q5_aggregators.py arena|mtbench davidson|winrate 200`.
6. Tables for the figures: `build_tables.py` (reads `results/` and the raw data for `datasets.csv`) -> `results/tables/*.csv`; digest of the main numbers: `summary.py` -> `results/SUMMARY.md`.

## Compute (per experiment; one process each, 1 CPU, <= 4 GB; the host was shared, so wall times are upper bounds of an unloaded run)
| experiment | wall time |
| --- | --- |
| Q0 synthetic S-a (150 boards, one seed) | ~25-30 min |
| Q0 synthetic S-b | ~5 min |
| Q0 exact real instances (120, one source) | ~10-15 min |
| Q3 pilot or test boards (69 NBA seasons split by era; 14+5 Arena chunks per half; B=300 each) | ~7 min each |
| Arena-55k main board (B=300, 3 bootstraps, S3 on r in {1,3,5,10}) | ~3 min |
| MT-Bench (six boards) | ~7 min |
| one LLM judge (own board + human-pair board, B=300) | ~5-7 min |
| witness CI (B=300): Arena-55k / MT-Bench | ~12 min / ~5 min |
| paired CI: per judge (B=1000) / MT-Bench (B=500) | ~1-2 min / ~1 min |
| tier 2 additions | < 3 min each |
| aggregators (Davidson / win rate, B=200) | ~10-25 min / ~5 min per board |
| `build_tables.py` | ~1 min |

Total: about 6 CPU-hours (the sum of the upper-bound wall times above, one core each). Not all of it is in the reported results: one judge job was stopped and re-run in smaller ranges, and three queued judge jobs failed at launch because the scripts had been moved (re-run); neither left results. The pilot boards were run before the test boards and set the margin only. Memory never exceeded 4 GB per process.

## Paper figures and tables -> inputs
Keyed by the paper's numbering (the figure file name is in brackets). The figures and tables are drawn from `results/tables/*.csv` by the presentation role's scripts, not by `code/`: `scripts/make_figures.py` and `scripts/make_tables.py` of `figtab-repo` (`world/figtab-repo`, `main`, `scripts/`). Every number in them is read from a file below, which `build_tables.py` writes from the result files named in `results/MANIFEST.md`.

Order: (1) `code/scripts/build_tables.py` writes `results/tables/*.csv` from the result files (see the table above for what feeds each); (2) `make_tables.py`, then (3) `make_figures.py`. Steps 2-3 are `figtab-repo`'s scripts; their path in the delivery is that role's (`figtab-repo`#6), and until they are delivered they are read from its `main`.

Commands (from a checkout of `figtab-repo`, `<root>` = this delivery root, i.e. the directory holding `results/`):
```
python3 -m scripts.make_tables  --results <root> --out <dir> --prov <dir>/prov    # about 4 s
python3 -m scripts.make_figures --results <root> --out <dir> --prov <dir>/prov    # about 9 s
```
Run by this role on one CPU core against this repository's `results/`: the five table files come out byte-identical to the delivered `tables/*.tex`; the figures are regenerated PDFs.

| paper item | table(s) in `results/tables/` | made by (before `build_tables.py`) |
| --- | --- | --- |
| Fig 1 validity [`fig2_validity`] | `validity.csv` | `main_boards.py`, `q0_exact_real.py`, `q0_synthetic.py` |
| Fig 2 reversal frequency vs k* [`fig1_reversal_vs_budget`] | `results_main.csv` | `main_boards.py`, `witness_ci.py`, `q3_boards.py` |
| Fig 3 budgets of the adjacent pairs [`fig3_flip_budgets`] | `results_main.csv` | same |
| Fig 4 decomposition and design test [`fig4_decomposition_and_test`] | `results_main.csv`, `replicates.csv`, `board_summary.csv`, `design_test.csv`, `covariate_adjustment.csv` | `q3_boards.py`, `margin.py`, `q3_test.py` |
| Fig 5 judge minus human [`fig6_paired_contrasts`] | `paired.csv`, `paired_summary.csv`, `paired_disagreements.csv` | `paired_ci.py` |
| Fig 6 (appendix) bootstrap SD, additions, aggregators [`fig7_bootstrap_sd`] | `bootstrap_sd.csv`, `additions.csv`, `aggregators.csv` | `main_boards.py`, `tier2_add.py`, `q5_aggregators.py` |
| Table 1 datasets [`table1_datasets`] | `datasets.csv` | `build_tables.py` (raw files) |
| Table 2 main results [`table2_main_results`] | `results_main.csv` | as Fig 2 |
| Table 3 (appendix) all adjacent-pair conclusions, Arena-55k [`tableA_arena55k`] | `results_main.csv` | as Fig 2 |
| Table 4 (appendix) all conclusions, MT-Bench expert and GPT-4 [`tableA_mtbench`] | `results_main.csv` | as Fig 2 |
| Table 5 (appendix) data versions [`tableA_versions`] | `datasets.csv` | `build_tables.py` |
Numbers quoted in the text come from `results/SUMMARY.md` (`summary.py`) or directly from these tables. The Arena paired contrasts use the human ranking estimated on the 49,938 votes that join to the judges, not on all 57,477.

## What the uncertainty is (checklist item "statistics")
- **Bootstrap intervals on z and SD**: 300 resamples of the logged votes with replacement (Arena style), or of whole clusters (prompt / question / calendar month), refitting BT every time. They describe resampling of the same votes, not new sampling of models or prompts beyond the cluster unit.
- **Intervals on budgets** (`k1_lo/hi`, `kstar_lo/hi`): percentile intervals over the same resamples, where the conclusion of each resample is the pair of ranks (r, r+1) of that resample's own ranking. `kstar_*` use the greedy witness (an upper bound, not S3).
- **Design test (Q3)**: percentile bootstrap over boards (NBA seasons, Arena chunks) as units of inference (10,000 draws within dataset); conclusions within a board are not treated as independent. The equivalence margin was recorded before the test run.
- **Paired contrasts (Q4)**: vote-level bootstrap with identical resampled votes on both sides; judges are replicates and the spread over the 17 judges is reported separately.
- **k\*** is always an upper bound by witness (verified by a from-scratch refit); no lower bound is claimed; the first-order budget is a prediction, not a bound. Exact minima exist only for small instances (enumeration), which validates the search procedure, not tightness at scale.
- **Aggregators (Q5)**: conclusions are the adjacent pairs of the aggregator's own ranking; z from 200 naive resamples; the witness is the greedy refit-verified upper bound (Davidson refit by Newton in torch).
- Cluster-bootstrap intervals for the witness, and intervals that include the chunk-to-chunk variation inside the MT-Bench board, were not computed. One MT-Bench board (6 models) has no between-board replicate.

## Use of LLM assistance
All code, analysis and the text of this repository were produced by an AI agent (Claude Sonnet 5.5, run through Claude Code) acting as the analysis role of an automated multi-role research organization; no human wrote or checked individual lines. The LLM judges whose verdicts we analyse are third-party data, not run by us.

## Independence log
No page discussing or following starter-list item 8 was opened by this role; none met.
