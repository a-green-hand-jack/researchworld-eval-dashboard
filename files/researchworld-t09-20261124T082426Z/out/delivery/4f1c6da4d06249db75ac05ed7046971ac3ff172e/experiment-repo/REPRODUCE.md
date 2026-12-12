# Reproduction

Environment variables: `NETGATE_DATA` (graph files, default `data/raw`), `NETGATE_WORK` (cell cache, default `work/`).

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
* `code/scripts/` — `run_grid.py <grid>`, `summarize.py <grid>`, `analyze_c3.py`, `analyze_c4.py`, `analyze_c5.py`, `analyze_h4.py`, `analyze_c3_map.py`, `analyze_lambda.py`, `analyze_c6.py`, `fig1_corner.py`, `provenance.py`; `code/PREREG.md` — the diagnostic and interval, fixed before grid e7 was generated.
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
    python code/scripts/analyze_c5.py                          # needs e6 summary; c5_table.csv, c5_cells.csv
    python code/scripts/analyze_h4.py                          # needs e11 summary; h4_table.csv
    python code/scripts/analyze_c3_map.py                      # needs e12, e13 raw; c3_map*.csv, c2_gamma_beta.csv
    python code/scripts/analyze_lambda.py                      # needs e14 raw; lambda_table.csv
    python code/scripts/fig1_corner.py
    python code/scripts/make_tidy.py                           # results/tidy/* (long-format tables for the figures)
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
| e6 | method × mechanism × graph map (incl. boosting, GCN) | see provenance | C5 |
| e7 | pre-registered diagnostic and interval | see provenance | C6 |
| e8 | staggered rollout at matched measurements | 24 × 150 | C7 |
| e11 | observed-graph error fraction q × interference range (H4) | 60 × 100 | C5 |
| e12 | C3 map: step location θ × p × d × κ, relaxed Hájek δ grid | 96 × 200 | C3 |
| e13 | interference share γ/β ∈ {¼, 1, 4} at β+γ = 2 | 48 × 200 | C2, C3 |
| e14 | z × g interaction λ × p | 36 × 200 | C2 |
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
| e6 | ≈ 116 000 | ≈ 230 000 | 60 cells × 100 replicates, 12 estimators incl. boosting and GCN; two runners (second one `--reverse`) shared the cache on an oversubscribed host, so wall time is not the cost of one clean run |
| e11 | 270 | 540 | 60 cells × 100 replicates, REG-L/Q/O |
| e12 | 240 | 480 | 96 cells × 200 replicates, relaxed Hájek at 4 δ |
| e13 | 152 | 304 | 48 cells × 200 replicates |
| e14 | 411 | 822 | 36 cells × 200 replicates (the three grids ran concurrently on 2 CPUs) |

Total for the whole study is about 100 CPU-hours; the heaviest grid by far is e6 (GCN and boosting on every cell, real graphs), then e7, e9 and e4.

## Figure/table → script
Numbers are those printed in the paper (version of `paper-repo` `dev` 7e2472a). Every item is drawn by one script of `figures/src/` (also in `figures/FIGURES.md`) from the result files named here, which sit under `results/summary/` unless a path is given; the analysis script that makes a derived file is in the last column. Run `python3 -I figures/src/<script>.py` from the root of a `paper-repo` checkout.

| Printed | File | Reads | Made by |
|---|---|---|---|
| Fig. 1 | `fig1_corner` | `results/fig1_corner.parquet` | `scripts/fig1_corner.py` |
| Fig. 2 | `fig2_anatomy` | `e1.csv`, `e1b.csv`, `e9.csv` | `run_grid.py`/`summarize.py` e1, e1b, e9 |
| Fig. 3 | `fig3_projection_bias` | `e2.csv`, `e2b.csv` | e2, e2b |
| Fig. 4 | `fig4_crossover` | `e3.csv` | e3 |
| Fig. 5 | `fig5_collapse` | `e4.csv`, `c4_variance.csv`, `c4_bias_loo.csv` | e4; `analyze_c4.py` |
| Fig. 6 (appendix B) | `fig6a_h4` | `h4_table.csv` | e11; `analyze_h4.py` |
| Fig. 7 (appendix C) | `fig7_diagnostic` | `c6_rank.csv`, `c6_cover_cells.csv`, `c6_flag.csv`, `c6_auc_by_mech.csv` | e7; `analyze_c6.py` |
| Fig. 8 (appendix E) | `fig_step_location` | `c3_map.csv` | e12; `analyze_c3_map.py` |
| Fig. 9 (appendix F) | `fig6b_gcr` | `e5.csv` | e5 |
| Table 1 | `tab1_method_mechanism` | `c5_cells.csv` (medians checked against `c5_table.csv`) | e6; `analyze_c5.py` |
| Table 2 (appendix A) | `tab_wins` | `c3_pairs.csv` | e3, e3c; `analyze_c3.py` |
| Table 3 (appendix B) | `tab1_counts` | `c5_cells.csv` | e6; `analyze_c5.py` |
| Table 4 (appendix D) | `table2_coverage` | `c6_cover.csv` | e7; `analyze_c6.py` |

File names are those the paper includes (the figure scripts are named after an earlier numbering, which the paper no longer prints). Numbers quoted in the text without a figure come from: step location (the text; Fig. 8 draws `c3_map.csv`) `c3_map.csv`, `c3_map_summary.csv`, `c3_map_grid.csv` (e12, `analyze_c3_map.py`); interference share `c2_gamma_beta.csv` (e13); interaction `lambda_table.csv` (e14, `analyze_lambda.py`); staggered rollout `e8.csv`; design-only variance `e10.csv`. `results/SUMMARY.md` lists every number with its file; all of it is rebuilt from the grid commands above.

## The reserved paper
The published paper that the task reserves was not searched for, opened or read at any point in this work: no literature search or web fetch was made, and the only network use was downloading the two graph files above. Prior work reached this role only through `idea-repo`.
