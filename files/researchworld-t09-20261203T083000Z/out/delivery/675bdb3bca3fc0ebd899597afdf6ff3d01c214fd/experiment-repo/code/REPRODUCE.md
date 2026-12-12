# Reproducing the results

Environment: Python 3.11.2, CPU only; `pip install -r code/requirements.txt` (pins in that file).
Everything is run from the repository root.

## Data
`bash code/scripts/fetch_data.sh` downloads and verifies (SHA-256) the two public graphs into `code/data/`:
- socfb-Stanford3.zip (Network Repository, nrvis.com), SHA-256 `b1221e414dbaf3278468f60881bac932e935b8813020157bc6fb3823f5e8720d`
- facebook_combined.txt.gz (SNAP), SHA-256 `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7`
Synthetic graphs are generated from the seeds in `code/netgate/experiments.py` (graph seeds 1000, 1001, ...).

## Run
One experiment: `python code/scripts/run_exp.py E1 --workers 4` writes one parquet shard per task
(= one graph instance x all its scenarios x R replicates) to `results/shards/E1/` (resumable: existing shards are
skipped), `--shard i --nshards k` splits the tasks over k processes. `python code/scripts/summarize.py E1 ...`
combines complete shard sets into `results/<exp>.parquet` and writes `results/summary/<exp>_cells.csv`.
`code/scripts/submit.sh` submits all experiments as 1-CPU jobs to the world's `local-compute` resource.
Replicate randomness: `np.random.SeedSequence([graph_seed, scenario_index, salt]).spawn(R)`; the exposure-probability
and Chin-variance Monte Carlo use fixed seeds (123, 321). Results are deterministic given the code and seeds
(sharding does not change them).

## Experiments (definitions in `code/netgate/experiments.py`)
| id | question (hypothesis in the Brief) | what varies |
|---|---|---|
| E1 | main accuracy: how accurate is the regression GATE, which specs, vs baselines (H1, H2, H4, H6) | 5 graph families x 5 graph seeds x 22 outcomes x 15 estimators, Bernoulli(0.5), 60 reps/instance |
| E2 | n and degree scaling of the variance under a correct specification (H1) | ER/BA/WS, n 500..8000, d 4..64, 3 graph seeds, 100 reps |
| E3 | misspecification / extrapolation: bias vs n and vs degree (H2) | ER/SBM, n 500..16000 and d 4..64, 8 exposure shapes, 3 seeds, 40 reps |
| E4 | design: Bernoulli vs graph-cluster randomisation (H3) | 7 designs x 4 outcomes x 7 graph settings |
| E5 | graph structure & baseline smoothness (H3, H5-adjacent) | SBM mixing, WS rewiring, BA degree, community/smooth baselines |
| E6 | wrong graph (H5) | drop/add fractions x interference strength gamma |
| E7 | real graphs (Stanford3, ego-Facebook) | 12 outcomes x 2 designs, 100 reps |
| E9 | diagnostic: why the E2 degree slope of the SD is 0.90 for ws(beta=0.1) with a smooth baseline | ws beta 0.1/0.5/1 and er, n=2000, d 4..64, iid vs smooth baseline, 3 seeds, 100 reps |
E8 (coverage / CV-reveals-error) is an analysis of the `_hc/_cl/_chin/_cv` columns of E1/E3/E7, not a separate run.

## Measured wall-clock (one 1-CPU job on the shared host, slowed by contention; E3 jobs were 8-9 tasks each)
E7 2 tasks 576 s; E6 3 tasks 1105 s; E4 6 tasks 1251 s; E1 4 tasks 1499 s; E3 8 tasks 4874 s.

## Script -> table map (all `python code/analysis/<script>.py`, from the repository root)
| script | reads | writes (`results/summary/`) | hypothesis |
|---|---|---|---|
| `scripts/summarize.py <EXP>` | shards | `results/<EXP>.parquet`, `<EXP>_cells.csv` | all |
| `analysis/scaling.py` | E2.parquet | `E2_scaling.csv` | H1 |
| `analysis/extrapolation.py` | E3.parquet | `E3_bias_vs_n.csv`, `E3_bias_vs_deg.csv`, `E3_bias_vs_ext.csv`, `E3_instance_bias.csv` | H2 |
| `analysis/ws_degree.py` | E9.parquet | `E9_degree_slopes.csv` | H1 (degree exponent) |
| `analysis/mechanism.py [e3|e4]` (about 2 min, 1 CPU) | E3.parquet, E4.parquet (+ graph seeds) | `MECH_E3_instances.csv`, `MECH_E3_summary.csv`, `MECH_E3_slopes.csv`, `MECH_E4_instances.csv`, `MECH_E4_cells.csv`, `MECH_E4_summary.csv` | H2 (mechanism test) |
| `analysis/designs.py` | E4_cells.csv | `E4_design_contrast.csv` | H3 |
| `analysis/accuracy.py` | E1.parquet | `E1_accuracy_by_shape.csv`, `E1_paired.csv`, `E1_cv_vs_error.csv` | main accuracy, H4, H6 |
E5/E6/E7 are read directly from their `_cells.csv` (graph error H5, real graphs).
