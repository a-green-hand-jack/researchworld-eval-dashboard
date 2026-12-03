# Reproduction

Everything is CPU-only Python; no GPU, no network after the two graph files are downloaded. All commands are run from the root of
this tree (the directory that contains `code/`, `results/` and this file).

## Environment
    python 3.11.2
    numpy 2.4.6   scipy 1.17.1   pandas 3.0.6   pyarrow 26.0.0   networkx 3.6.1   scikit-learn 1.9.1   torch 2.14.1 (CPU)
    pip install numpy scipy pandas networkx scikit-learn pyarrow torch --index-url https://download.pytorch.org/whl/cpu   # torch only for the GCN estimator (grid e6)
Dependencies are listed in `code/requirements.txt`. `results/provenance.json` records the versions, a hash of the code and the seeds used for each file.

## Data (two public graphs, no account needed; everything else is simulated)
    mkdir -p data/raw && cd data/raw
    curl -fLO https://nrvis.com/download/data/socfb/socfb-Stanford3.zip
    curl -fLO https://snap.stanford.edu/data/facebook_combined.txt.gz
    sha256sum -c <<'H'
    b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d  socfb-Stanford3.zip
    125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7  facebook_combined.txt.gz
    H
The loader reads `data/raw` (override with `NETGATE_DATA`). Stanford3: 11,586 nodes, 568,309 edges (Traud, Mucha and Porter 2012; Network Repository, CC BY-SA).
ego-Facebook: 4,039 nodes, 88,234 edges (McAuley and Leskovec 2012; SNAP, citation requested). The graphs are not redistributed in this tree.
Both are reduced to their largest connected component; the parameter `q` < 1 keeps each edge with probability q under a fixed seed to vary the degree on real topology.
Outcomes are synthetic on every graph (the real graphs supply topology only).

## Layout
* `code/netgate/` — the bench: `graphs.py`, `outcomes.py` (fixed potential outcomes, exact GATE), `ctx.py` (exposure map), `designs.py` (Bernoulli, graph cluster randomisation),
  `estimators.py` (DM, REG-L / -Lc / -Q / -G / -O, HT and Hájek with relaxed exposure, exact HT variance), `theory.py` (exact projection bias, leverage),
  `intervals.py` (iid / HC2 / HC3 / network sandwich / cluster-robust / assignment-resampling standard errors), `diagnostics.py`, `ml.py` (boosting, GCN), `runner.py`, `grids.py`.
* `code/scripts/` — `run_grid.py <grid>`, `summarize.py <grid>`, `analyze_c3.py`, `analyze_c4.py`, `analyze_c6.py`, `fig1_corner.py`, `provenance.py`; `code/PREREG.md` — the diagnostic and interval, fixed before grid e7 was generated.
* `results/raw/<grid>.parquet` (one row per replicate), `results/summary/<grid>.csv` (one row per cell × estimator, Monte-Carlo CIs), `results/fig1_corner.parquet`,
  `results/provenance.json`, `results/README.md` (column schema), `results/STATUS.md` (what ran), `results/SUMMARY.md` (findings with the conditions they hold under).

## Seeds
Every cell is seeded from the SHA-256 of its configuration xor `--seed` (default 0); replicate r uses the r-th child of that `SeedSequence`. Grids that extend another
(`e3c` on `e3`) replay its draws through the `seed_cfg` field, so estimators are compared on identical replicates. `e10` fixes the graph, the heterogeneity and the noise per cell and
redraws only the assignment (the pure design variance).

## Commands (one grid = one command; cells are cached in `$NETGATE_WORK`, default `work/`, so an interrupted run resumes)
    python code/scripts/run_grid.py <grid> --workers 2        # writes results/raw/<grid>.parquet
    python code/scripts/summarize.py <grid>                    # writes results/summary/<grid>.csv
    python code/scripts/run_grid.py <grid> --reverse --workers 2  # optional second runner on the same cache, from the last cell (e6 only); the first runner writes the table
    python code/scripts/analyze_c3.py                          # needs e3 and e3c
    python code/scripts/fig1_corner.py
    python code/scripts/provenance.py

| grid | what | cells × replicates | claim |
|---|---|---|---|
| e1 | iid slice: n × d × p × σ, correct model | 150 × 400 | C1 |
| e1b | C1 across graph families | 32 × 300 | C1 |
| e2 | bias vs exact projection: κ × shape × p × d × σ | see `results/provenance.json` | C2 |
| e2b | bias plateau in n | 24 × 200 | C2 |
| e3, e3c | regression vs HT / relaxed Hájek / DM as d grows (e3c adds δ on the same draws) | 100 × 300 | C3 |
| e4 | collapse in Z across graph families, incl. thinned Stanford3 and ego-Facebook | see provenance | C4 |
| e5 | GCR cluster scale | see provenance | C7 |
| e6 | method × mechanism × graph map (incl. boosting, GCN); **not in the paper**, unfinished (30 of 60 cells cached) | see provenance | C5 |
| e7 | pre-registered diagnostic and interval | see provenance | C6 |
| e8 | staggered rollout at matched measurements | 24 × 150 | C7 |
| e9 | standard-error / interval comparison as n grows | see provenance | C1, C6 |
| e10 | design-only variance (graph, heterogeneity, noise frozen; assignment redrawn) with the same standard errors | 128 × 500 | C1, C6 |

## Compute (measured on shared 2-CPU containers; CPU-seconds = wall × 2)
| grid | wall (s) | CPU-s | note |
|---|---|---|---|
| e1b | 384 | 768 | |
| e2b | 64 | 128 | |
| e3 | 1088 | 2176 | exact HT variance included |
| e1 | 2720 | 5440 | 150 cells × 400 replicates; shared host (wall time depends on load) |
| e2 | 4104 | 8208 | 320 cells × 200 replicates |
| e10 | 5359 | 10718 | 128 cells × 500 replicates, 8 standard errors per replicate |
| e8 | 20 | 40 | |
| e3c | < 60 | < 120 | no exact HT variance |
| e5 | 8016 | 16032 | 112 cells × 150 replicates, Louvain partitions per replicate |
| e4 | 14933 | 29866 | 261 cells × 200 replicates, incl. Stanford3 up to n = 11586 |
| e9 | 17285 | 34570 | 48 cells × 100 replicates, 9 intervals each (resampling B=100), shared host |
| e7 | 30523 | 61046 | 480 cells × 120 replicates; 2 bootstrap intervals (B=200) and 3 diagnostics per replicate |
| e6 | unfinished: 30 of 60 cells done after about 5 h on two runners (GCN cells are slow); no summary table exists | | not used by any figure, table or number of the paper |

Total for the whole study is expected to be a few tens of CPU-hours; the single heaviest grids are e1 (n up to 8000, d up to 80) and e4/e6 (real graphs).

## Figure/table -> script (the paper's Appendix table of scripts; run from the root of the delivered tree as `python3 -I figures/src/<script>`)
| Item | Script (`figures/src/`) | Result files read (`results/summary/`) |
|---|---|---|
| Fig. 1 (corner) | `fig1_corner.py` | `results/fig1_corner.parquet` |
| Fig. 2 (anatomy, C1) | `fig2_anatomy.py` | `e1, e1b, e9` |
| Fig. 3 (projection bias against its exact prediction, C2; appendix `fig3_bias.pdf`) | `fig3_bias.py` | `e2, e2b` |
| Fig. 4 (crossover, C3) | `fig4_crossover.py` | `e3` |
| Fig. 5 (collapse, C4) | `fig5_collapse.py` | `e4, c4_bias_loo_cells` |
| Fig. 6 (GCR, C7; staggered, C7) | `fig6b_gcr.py`; `fig6c_stag.py` | `e5`; `e8` |
| Fig. 7 (diagnostic, C6) | `fig7_diagnostic.py` | `c6_rank, c6_cover` |
| Bound figure (C6) | `fig7c_bound.py` | `c6_B_vs_bias` |
| Tables (paired wins; coverage by regime) | `tables.py` | `c3_pairs, c6_cover` |

Analysis scripts that write the summary files the figure scripts read (`code/scripts/`): `summarize.py <grid>` (per-cell tables), `analyze_c1.py`, `analyze_c3.py`, `analyze_c4.py` (C4, incl. leave-one-family-out bias `c4_bias_loo_cells.csv`), `analyze_c6.py` (C6), `export_tidy.py`, `provenance.py`.
The paper's numbers are macros written by `paper/make_numbers.py` from these files.

### Grids not (yet) in the paper's figures
Defined in `code/netgate/grids.py`, summarised in `results/SUMMARY.md` (findings F10-F12 and later): e11 (GCR designs, diagnostic audit), e12 (bias-aware width against n), e13 (theta x delta for the relaxed Hajek rule; `scripts/analyze_c3b.py`), e14 (gamma/beta sweep; `scripts/analyze_gamma.py`), e15 (pure-neighbourhood-misfit variance ratios; `scripts/analyze_h1b.py`), e16 (fixed d^2/n; `analyze_h1b.py` writes `results/summary/h1b_e16.csv`), e17 (transport, thinned real graphs); the width-law fits are `scripts/analyze_c6b.py`.

Exact worst-case bias B* (PREREG A2, SUMMARY F15): `python3 scripts/replay_bstar.py e7 e11` recomputes the estimator weights of every stored replicate from its seed and writes `results/raw/bstar_e7.parquet`, `bstar_e11.parquet` (kbar, B*(M-hat), B*(M*)); `python3 scripts/analyze_bstar.py` then writes `results/summary/c7_bstar_{cover,score,loose,cells}.csv`. The bound itself is `netgate/bstar.py`. Their run times are in `results/STATUS.md` once each finishes.

## Status of e6 (boosting, GCN)
Grid e6 (method x mechanism x graph map, claim C5) is **out of the paper's scope**: the paper reports least squares on fixed features (REG-L/Q/G/O, HT, DM) and states no result for boosting or GCN. No figure, table or number of the paper reads e6. At the time of writing 30 of its 60 cells are cached in the cell cache and two runners continue; `results/summary/e6.csv` is written only when all cells are done, so it does not exist yet and no partial e6 number is published. If e6 finishes, its summary and a SUMMARY entry will be added under `results/` and this file updated; if it does not, the learned-regressor rows stay missing (nothing is imputed). `torch` is needed only for the GCN estimator of e6.

## Record on the withheld source paper
None: the published paper this study derives from was not searched for and was not met by the analysis role.
