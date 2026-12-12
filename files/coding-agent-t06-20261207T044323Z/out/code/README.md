# Reproduce: Beyond the Edit Fraction

`paper.pdf` is the anonymous NeurIPS 2026 main-track-format manuscript (7 main-text pages; references p. 8, appendix pp. 9–10, filled checklist pp. 11–13). It is a research artifact, not an actual conference submission or acceptance claim. The editable source is `paper/main.tex`, with `paper/appendix.tex`, `paper/checklist.tex`, `paper/references.bib`, the unchanged official `paper/neurips_2026.sty`, and `paper/generated/`. `research/design.md` and `research/protocol.json` fix the study questions, denominators, failure rules and execution grid. A Chinese summary is at the end of this README.

## Install and fetch (Linux CPU)

Tested on x86_64 Linux, Python 3.11.2, with `requirements.txt` fixing all Python package versions. Fresh TeX build used pdfTeX 1.40.24 from TeX Live 2022/Debian, bibtex and latexmk 4.79 (system packages `latexmk`, `texlive-latex-recommended`, `texlive-latex-extra`, `texlive-fonts-recommended`). `curl` is needed only to obtain the raw archives. Run in the extracted bundle root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python code/fetch.py
python code/test_study.py
```

The fetch script validates all four SHA-256s, including already present files. To download manually, copy the pinned URL and destination from `code/fetch.py`, then run it to validate. No credentials are needed. Raw files are to be placed under `data/` only; they are excluded from the distributed bundle. Do not redistribute prompt or response text.

| Root-relative file | Public source and immutable revision | License | SHA-256 |
|---|---|---|---|
| `data/arena55.csv` | [LMSYS / LMArena Arena-55K](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k), `18c298340948c0e7f7727399fd459cca6ce0ca6f`, `train.csv` | Apache-2.0 | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| `data/mt_human.parquet` | [LMSYS MT-Bench](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments), `f7d2896d2cc5d80f8b55c2bbc722613555233c25`, human parquet | CC BY 4.0 | `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769` |
| `data/mt_gpt.parquet` | same MT-Bench revision, `gpt4_pair` parquet | CC BY 4.0 | `57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71` |
| `data/nba.csv` | [FiveThirtyEight Historical NBA Elo; underlying game data from Basketball-Reference](https://github.com/fivethirtyeight/data/tree/4c1ff5e3aef1816ae04af63218015066e186c147/nba-elo), `4c1ff5e3aef1816ae04af63218015066e186c147`, `nbaallelo.csv` | CC BY 4.0 | `d46ed3540ee8d9eca31b3e94cc8c777e0be5156173d814ebf65b8195e8d616bc` |

## Two build paths

**Fast, using the distributed exact-refit outputs:** no raw data or network required after dependencies are installed.

```sh
python code/report.py
python code/verify.py
sh build.sh
```

**Fresh raw-input computation and rebuild:** use a new result directory to force all fits (the runner would otherwise reuse validated shards). Subsequent commands never collect new human or GPT judgments.

```sh
python code/meter.py python code/run.py --workers 4 --out rebuilt-results
python code/report.py --results rebuilt-results --assets paper/generated
python code/verify.py --replay rebuilt-results --data data
sh build.sh
```

If all outputs from a partial run share the same revision, rerun the same command; complete readable shards are reused, and the results reducer rejects missing, incompatible, extra or invalid shards. If a file is truncated severely enough for the load to fail with a zip exception, remove that *one* shard and rerun. Do not combine revisions. To use regenerated results rather than published ledgers for a standalone audit, pass `--results rebuilt-results` and omit `--replay`. For PDF-only rebuilding from the provided generated files, `sh build.sh` alone suffices. Remove `build/` to force a clean TeX pass.

Observed production (after download): 49.18 seconds elapsed, about 131 CPU seconds across the parent and 4 workers, one BLAS thread each, Xeon Gold 6230. The fresh copied-tree replay took 48.80 seconds, 128.23 CPU seconds and a peak sampled combined RSS of 910,840 KiB (sums child RSS and can double-count shared pages; max single process 319,624 KiB). Allow a few minutes on 4 CPU cores, or pass `--workers 1` for a smaller machine. Inputs take ~194 MiB; persisted trials ~14 MiB. Download time varies. `code/meter.py` measures the process tree on Linux; `research/verify/` includes exact metering and run logs. The root seed is `20261207` (separate `71201` canary), and the stream is `numpy.random.default_rng(SeedSequence([root, job_index, arm_index]))`, i.e. PCG64 with the pinned version. Job order is contract order in `research/protocol.json` (the two matched MT panels become one job at the Human slot); arm order is uniform, matchup, question when applicable. Worker count is not part of the random seeds. Same-host raw replay was byte-identical for all shard files and the manifest. Cross-platform BLAS/solver floating-point byte parity is not assumed; inspect material numeric differences and numerical ties rather than declaring hash-level agreement across platforms.

## Where each result comes from

`code/cohorts.py` builds fixed schedules, `code/bt.py` fits ridge BT and computes certificates and witnesses, `code/run.py` creates masks and persists metrics, `code/report.py` performs all reductions and renders **every** table and figure, and `code/verify.py` independently re-reduces risk/discordance intervals, validates display points, and (with `--data`) performs an independent Arena fit and certificate/witness check. `code/test_study.py` independently optimizes all masks of a small synthetic fixture; it is not empirical evidence.

| Exhibit | Generated asset | Evidence |
|---|---|---|
| Table 1 cohorts/bounds | `paper/generated/cohorts.tex` | clean scores, roster, observed pairs, directed scans and certificates (`results/cohorts.json`) |
| Figure 1 top-1 risk | `paper/generated/risk.pdf` | `results/plot_points.csv`, `plot_panels.json`, same `summary.csv` and `contrasts.csv` |
| Figure 2 runner-up tail survival | `paper/generated/tails.pdf` | `results/tail_points.csv`, exact original-runner gap in each saved trial, smallest clean-gap NBA season |
| Table 2 NBA anchor and witnesses | `paper/generated/nba.tex` | season slices of `summary.csv`, `contrasts.csv`, `cohorts.json` |
| Table 3 matched MT and question bursts | `paper/generated/mt_extra.tex` | matched 1% and 2% cells with their two directed discordances |
| Table 4 roster/matching sensitivities | `paper/generated/sensitivity.tex` | restricted Arena and unmatched MT-Bench rows in the same summary files |
| Numerical prose | `paper/generated/numbers.tex` | `results/numeric_sources.json`, `numeric_rows.json`, `numeric_claims.json` with row/field provenance |

An NPZ arm array indexes `[label_vector, draw, budget, metric]`; label-vector order is Human then GPT-4 for `mt_pair.npz`, otherwise length one; draws are zero-indexed; the budget order and realized counts are in `protocol.json` and each NPZ `ks`. The five metrics in order are max other-minus-incumbent score (exact and local), total Kendall pair inversions, and score gap to the original runner-up (exact and local). Keep the incumbent fixed across all masks. For a top-1 event, compare the first field with `-1e-9`. All mask fingerprints are SHA-256 of concatenated little-endian int64 row-index sequences at the largest budget, one sequence per draw. No raw text, rater IDs, or row-level witness lists appear in the release. `None` witness means no tested strict reversal, not proof of immunity. The Monte Carlo unit is the edit mask on a fixed archive, not a voter, game, or dataset draw. No hidden data split, tuning, platform interaction, or judge quality scoring was done.

## Sources, provenance and run history

We used only the individually specified starter publications and the pinned data/schema records, never a topical literature search or citation-graph exploration. No excluded material was encountered. Consulted source locations and claims are in `research/literature.md`. The foundational 1952 source was credit-checked against its authoritative bibliographic record and the method as presented by Chiang et al.; full original PDF access was blocked. The NeurIPS 2026 [official formatting bundle](https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip) has SHA-256 `82473931e3ef710fcd3f4a8cd4119b9de32e56825f90f9e5a6d55f2d01b817d9`; included `.sty` SHA-256 `c3fc2894e83d2517ca18b66741d6c595986d97957dc08ec08bb2125a7ec4555a`. The [main-track rules](https://neurips.cc/Conferences/2026/MainTrackHandbook) limit submitted content to 9 pages. No tuning after final results; figure intervals, diagnostic data reduction and layout were audited after computation. Early tooling issues and verification scope are listed in `research/AUDIT.md`. All planned stochastic and witness cells completed. No witness under some caps and no measured top-1 changes in several panels are outcomes, not failed runs. LLM use for design, coding, auditing and drafting is disclosed in the paper; no runtime LLM calls are needed.

## 中文摘要

在固定赛程、只反转已有胜负的条件下，编辑比例不足以解释榜首的稳定性。在名义 1% 预算下，Arena 从均匀随机编辑的 12.50% 榜首变动率上升到按对阵聚集编辑的 20.30%；NBA 2006 赛季则从 37.84% 降至 28.94%，但另一些赛季方向相反。两个完全相同赛程的 MT-Bench 标签集合在该预算的各 5,000 次重放中都未出现榜首变动。Arena 的确定性下界和重拟合反例吻合：任何不超过两条记录的反转都保住榜首，三条记录就可能使榜首易位。这些结论针对固定公开快照、指定扰动和同一 ridge Bradley–Terry 评分器；重放区间不代表未来投票、其他裁判或其他联赛的抽样不确定性。
