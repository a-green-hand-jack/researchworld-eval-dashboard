# Reproduction (analysis role)

Paths: in experiment-repo `src/`, `tests/`, `configs/`, `tools/` and `results/` sit at the root; in the delivery (paper-repo) the first four are under `code/` (`code/src`, `code/tests`, `code/configs`, `code/tools/refresh.sh`) and `results/` is at the root, so read every `src/…`, `tests/…`, `configs/…`, `tools/…` below as `code/…` there. Everything below is run from that root (the repository root of experiment-repo, or the delivery root); all numbers in the paper come from `results/main_runs.csv` and `results/analysis/*.csv`, produced by the scripts named here.

## Environment
Python 3.11-ish venv with: torch 2.14.1 (CPU build), numpy, scipy 1.17.1, pandas 3.0.6, matplotlib 3.11.2 (see `code/requirements.txt` for exact versions printed at delivery). No GPU, no network, no external data: the data are the exhaustive set of p² pairs `(a,b) -> (a+b) mod p` built in memory (`code/src/grok.py`, `OPS`); p=59 (core, MLP), p=113 (transformer reference). There is no data version to pin.

## What runs
| step | command | role |
|---|---|---|
| tests | `python3 code/tests/test_grok.py` | AdamW equals `torch.optim.AdamW`; a model's trajectory does not depend on its batch-mates; random-label null; init-norm law; censored-regression recovery |
| config | `python3 code/configs/make_configs.py` | writes `configs/main_cells.json`, `extra_cells.json`, `shards/*.json` (cells; seeds = 100·exp+rep) |
| MLP runs | `python3 code/src/runner.py code/configs/shards/shardNN.json results/main --skip-existing` (each shard single-thread) | writes one `results/main/<cell>.npz` (series every 20 steps + meta) per cell |
| transformer runs | `python3 code/src/transformer.py code/configs/transformer_cells.json results/main --only <name>` | reference (Nanda et al. setting) + small size sweep |
| per-run table | `python3 code/src/summarize.py results/main results/main_runs.csv` | t_fit/t_gen/delay/outcome/norms per run |
| analysis | `python3 code/src/analyze.py results/main_runs.csv results/analysis` | cell table, width trends + TOST, s-shift, clock check |
| analysis 2 | `python3 code/src/analysis2.py results/main_runs.csv results/analysis` | t_fit/t_gen width slopes, c per run/cell, C1 shift fits + c-invariance, 1/wd scaling, capacity (w_mem, w_alg), Q2a held-out, P5 held-out, original-form clock |
| manifest | `python3 code/src/manifest.py results/main results/main_manifest.csv` | planned vs present cells |
| tests | `python3 code/tests/test_analysis2.py` | known-answer tests of the second-stage analyses |
| scope cells | `python3 code/configs/make_scope.py`; shards `shardy_*` | E1fit (5-step t_fit), E0 (wd=0), E6 (p=97), E7 (x-y, x^2+y^2) |
Pilot: `code/configs/cells_pilot{A,B,C}.json` → `results/pilot/` (`pilot_runs.csv`, `npz/`).

## Seeds and timing
Seed = 100·experiment id + repetition (init stream, data split); transformer seeds 1100–1103, 1200–1203. Per-cell wall time is stored in each npz meta (`info.seconds`): 4–8 CPU-min per 8-model cell for the MLP at w=32–256 on a shared host; transformer reference ≈0.5 s/step.

## Which script makes which table/figure
See `results/analysis/README.md` (written with the final analysis).

## N4 (idea-repo#8)
| step | command |
|---|---|
| cells and jobs | `python3 configs/make_n4.py` (writes `configs/n4_cells.json`, `n4_split_cells.json`, `shards_n4/*.json`; one job per (family, seed)) |
| runs | `python3 src/runner.py configs/shards_n4/<job>.json results/n4_split --skip-existing` (per-seed output `results/n4_split/<cell>_seed<s>.npz`); 222 single-seed runs; wall time per run is in each npz meta (`info.seconds`): 2–300 s for w ≤ 640 at p=127/43 except the p=43 w=16/24 cells (200–270 s: 100 000-step budget) and capacity runs at p=113/127 w=48–96 (1 000–6 000 s) on the shared host |
| merge | `python3 src/merge_cells.py results/n4_split results/main <cell> …` then `python3 src/summarize.py results/main results/main_runs.csv`; `python3 src/manifest.py results/main results/main_manifest.csv` (340/340 cells after the p=43 extension `N4add43_std_w256`, `N4add43_std_w320`) |
| analysis | `python3 src/analysis5.py results/main_runs.csv results/analysis hm` (capacity bracket and H_M; run and committed before the delay cells were merged), `… full`, `… ext` (extended p=43 grid, precedence), `… extpower` (simulated power), `python3 src/analysis6.py results/main_runs.csv results/analysis` |
| tests | `python3 tests/test_analysis5.py` (`results/tests_analysis5_output.txt`) |
| N5 (idea-repo#8, Brief rev 17/18; separation power `python3 src/n5_separation.py results/analysis`) | `python3 configs/make_n5.py` writes `configs/n5_cells.json`, `n5_split_cells.json`, `shards_n5/`; run each shard with `python3 src/runner.py configs/shards_n5/<shard>.json results/n5_split --skip-existing`; merge with `src/merge_cells.py results/n5_split results/main <cell> …`, then `summarize.py`, `manifest.py`; scoring `python3 src/analysis7.py results/main_runs.csv results/analysis <restate|predict|power|hm71|final>` (rules in design.md "N5", results in "N5 results"; `N5_WMEM71=64` in the environment gives the power variant with w_mem(71) fixed; the run order was restate, predict, power, hm71 (after the capacity cells), then final after all cells were merged) |
| N5 plateau cross-check (experiment-repo#13) | `python3 src/analysis8.py results/main_runs.csv results/analysis` (reads the merged runs, writes `n5_plateau_*.csv`; needs the N5 cells merged); test `python3 tests/test_analysis8.py` |
| α-manipulation pricing (experiment-repo#15) | `python3 src/alpha_power.py results/analysis 300`; `python3 src/alpha_p97_contrasts.py` | simulation only (reads `n5_plateau_slices.csv`), ≈ 1 min; post hoc contrasts on existing p=97 cells; no new run |
| Alpha test at p=71 (experiment-repo#15, Brief rev 23; design.md "Alpha test at p=71" parts 1-2) | `python3 configs/make_alpha.py` writes `configs/alpha_cells.json`, `alpha_split_cells.json`, `shards_alpha/`; run each shard with `python3 src/runner.py configs/shards_alpha/<shard>.json results/alpha_split --skip-existing` (A71cap, Q17cap, then A71add; Q17rep43); merge with `src/merge_cells.py results/alpha_split results/main <cell> …` (done by `tools/refresh.sh`); `python3 src/analysis9.py results/main_runs.csv results/analysis <cap|power 2000|final|rep43|tfit>`; test `python3 tests/test_analysis9.py`; post hoc sensitivity (experiment-repo#20): `python3 src/analysis10.py results/main_runs.csv results/analysis <grid 600 | curv 500 0.5 | curv 500 2.0 | loc | skew 2000 | lssim 1000 | lsskew 2000>`, test `python3 tests/test_analysis10.py` | `power` ≈ 2 min; shards 1 thread, 2 s–1 h each |
| Totals and package | `sh tools/refresh.sh` (`sh code/tools/refresh.sh` in the delivery; merge, summaries, every analysis, ≈ 30 min on 2 cores); `python3 src/cpu_hours.py results/main_runs.csv results/analysis` | `cpu_hours.csv` |
