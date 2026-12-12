# Score-only benchmark panel study: analysis and replay

This directory is the analysis package for two separate leaderboard score banks. It does not evaluate models or download their weights. The estimator is a static panel plus a train-centered readout; uncertainty is conditional on retrospective groups, not a guarantee for a new model. For display files see [`DISPLAY_SCHEMA.md`](DISPLAY_SCHEMA.md), for the pre-outcome study card see [`DESIGN.md`](DESIGN.md), and for provenance and limitations see [`PROVENANCE.md`](PROVENANCE.md).

## CPU reproduction

From this directory, on Linux with Python 3.11.2, Bash, GNU `xargs`, and `curl`:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
JOBS=4 bash run_all.sh ./raw ./replay
```

The output directory must not exist. `benchpanels.acquire` downloads the MTEB results tarball and Open raw parquet from pinned snapshots and checks SHA-256. With those exact files already present, use `OFFLINE=1`; `benchpanels.data` still verifies their hashes. The launch script partitions all nine regimes and 45 folds over CPU workers, with one BLAS thread per process. Use fewer workers if memory is limiting. Nothing queries external sources after acquisition. Use `git lfs pull` for the released `results/` fixtures if a clone used LFS pointers. `python -m benchpanels.publish NEW_RESULTS replay/prepared replay/cases replay/summary replay/checks` makes the release payload and its SHA-256 inventory. The pinned inputs plus one workspace fit within 1.2 GiB including outputs; allow ~2 GiB for an additional replay. Network time varies. The measured five-worker fresh offline run including tuning, aggregation, checks and whole-study replay comparison took approximately 11 minutes wall time on the shared worker host. Fold CPU times and wall times are recorded in `results/summary/timing.csv` (not model execution/evaluation costs).

Pinned input table:

| Input | Revision | Use |
|---|---|---|
| `embeddings-benchmark/results` | `6dabbcc68c28ea5f180ce7df79347b3ca9cc6383` | MTEB score results (CC0-1.0) |
| `embeddings-benchmark/mteb` metadata | `5a83aafe4e7140d0606b96f59448c704f31dbf76` | English v2 task/split/metric references extracted once into `benchpanels/mteb_tasks.json` |
| `open-llm-leaderboard/contents` | `9c09a7cae43334062a82cb164f2ef255013dafa2` | Six generative raw score columns, separate complete bank |

Open Leaderboard does not declare a score-table licence in the frozen material. The raw parquet and derived complete Open score matrix are not distributed here. In the Open case tables only the truth column is omitted; all predictions, row/task keys, panel metadata, and score-independent IDs (plus source index) are provided. `data.read_open` regenerates the exact coordinate bank from the public pin; `summarize.fold_data` and `verify.audit_one_fold` rejoin truth by `(row,task)` without modifying predictions. No raw MTEB archive or Open table is packaged. Embedding and generative scores are not pooled or normalized against other models.

For determinism, run again into `replay2` and compare full predictions and fit artifacts (exact; excludes timing), and summaries (CSV tolerance, Parquet exact):

```sh
OFFLINE=1 JOBS=4 bash run_all.sh ./raw ./replay2
python -m benchpanels.verify replay/prepared replay/cases replay2/checks/determinism.json --replay replay2/cases
python -m benchpanels.verify replay/prepared replay/cases replay2/checks/fresh-summary-reproduction.json \
  --summary replay/summary --fresh-summary replay2/summary
```

## Fixed design and tuned controls

The solver uses pairwise complete products centered at the column training means, count shrinkage `n/(n+20)` off-diagonal toward zero for pooled moments, then shrinks scenario moments around that same mean toward pooled with `n_g/(n_g+20)` on all entries. Both moments are eigenvalue-floored at `1e-4` in column-standard-deviation coordinates (pooled variance floor `0.01` points²). Scenario activation requires at least 10 canonical rows and joint counts ≥5 for half the allowable pairs, and three such scenarios. Greedy candidates minimize average per-target squared residual risk, with ties settled by the stored task order. Both group policies mix half pooled and half scenario mean or maximum. Coverage orders by historical count; diversity starts at the absolute-correlation medoid and greedily maximizes minimum correlation distance. All selectors share the affine predictor (or the matched comparator), solve using the obtained subset only, and never consult the test mask before panel ordering.

All randomization derives from seed `18497241` and hashed scoped keys (`splits.rng_for`); inner tree seeds are fixed to 71 and outer tree fits to 77. Two inner group-disjoint folds use seeded fixed-target and complement panels with quantities of probes 1/2/3/5 (Open) and 1/3/8/16 (MTEB). Factor penalties are 0.3, 2, and 8, for ranks {1,2,3,5} or {1,2,4,8,12} respectively; always include a separately tuned rank-one reference. Masked ridge ALS on scores centered and scaled by train column mean and SD (SD floor 0.5 score points) uses SVD initialization and at most 100 full alternations, relative objective stopping tolerance 1e−5. At test it infers a new row's factors by ridge least squares against its obtained probes only. For Open, the 100-tree ExtraTrees reference tunes `max_features ∈ {0.7,1.0}` and `min_samples_leaf ∈ {2,10,30}`. It fits a shared multi-output regressor for each outer panel on all nonprobes using complete historical rows; exactly the same acquired inputs as the affine readout. Inner tuning uses equal targets within model, models within validation group, with group-exposure averages over inner panels, never outer outcomes.

## Functions that generate evidence

| Evidence | Producing functions | Key outputs |
|---|---|---|
| Source validity/cardinality/lineage | `data.read_mteb`, `get_mteb_score`, `read_open`, `deduplicate`, `apply_groups`; `summarize.source_summary`, `score_blind_split_audit` | `results/prepared/<bank>/` and `results/summary/{source_summary,split_audit}.csv` |
| Outer split and support perturbations | `run.outer_assignment`, `splits.group_folds`, `familiar_folds`, `thinning` | Fold `heldout.parquet`, `train_masks.npz`, `DONE.json`; `summary/support.csv` |
| Panel and affine readout | `model.fit_moments`, `select_scenarios`, `greedy`, `predict_affine`; `run.save_fold` | `panels.parquet`, `cases.parquet`, `returns.parquet`, `fits.parquet`, `scenarios.parquet` |
| Predictor comparators | `predictors.tune`, `fit_factor`, `predict_factor`, `Trees.predict` | `tuning.parquet`, fold `DONE.json`, matched cases and `effects.csv` |
| Matched performance and budget | `summarize.curve_records`, `pair_records`, `summarize_groups`, `decisions` | `curves.csv`, `effects.csv`, `decisions.csv`, `decision_points.csv`, group arrays and `tail_gate.csv` |
| Mechanism, variation, exact audit | `summarize.audit_pairs`, `random_panel_spread`, `risk_calibration`, `matched_risk_rows`, `model.exact_audit` | `disagreement.csv`, `random_spread.csv`, `risk_checks.csv`, `risk_rank_checks.csv`, `exact_train.csv` and panel–group arrays |
| Theory / verification | `theory.checks`, `verify.audit_one_fold`, `independently_compute`, `compare_replay` | `results/checks/` numerical identities, case/summary/reproduction reports |

## Coordinate conventions

- `results/cases/<bank>/<split>/<stress>/fold<i>/` is an outer fold; `panel_id` has only fold-local meaning. Zero-indexed `row` and `task` index the same bank's `prepared/*/rows.parquet` and `tasks.csv` in file order. Each case is `(panel_id, predictor, row, task)` with raw prediction in score points. `heldout.parquet` lists **every** held-out row, including unscorable rows. `unit` is the aggregation group for the split; `group` is the primary lineage proxy. `train_masks.npz` arrays use local `eligible` indices into `train_rows` and bank columns; `pooled_counts` and `group_counts` are counts after thinning. An empty group-axis means no fitted group of ≥10 training rows.
- `panels.parquet`: `block='@complement'` is deployment. Other blocks exclude **all** their targets from probes. `panel` is the planned ordered acquisition, `targets` the scored task IDs before masking. `returns.parquet` has one row per panel/model, `returned_mask` bit j iff bank task j was in the panel **and** returned. `n_targets=0` means undefined model error, not zero loss. Raw predictions are clipped to metric bounds on evaluation only: [0,100] or [-100,100] for Spearman coefficients. `risk_*` entries are mean squared score points for the planned fully observed panel, regardless of realized returns. `scenario_risks` uses the order in `fits.supported_scenarios`; `risk_objectives` order is pooled, mean, max. `exact_train.parquet` contains exhaustive **training criterion** optima (not models scored with a test oracle panel).
- A fixed curve pools all disjoint target-block cells per model; random averages scorable draw means per model before group aggregation. `n_cells` is distinct model/target cells, `n_panel_cells` keeps repeated panel exposures. In the deployment random comparison, within each draw intersect that draw's complement with the deterministic policy's complement before computing paired losses; the union count in `n_cells` is not the set of every draw's targets. Within `fixed_complement` use only the final nested complement's recorded targets; as in the unfiltered deployment curve, the returned-score distribution is over all held-out rows. Full-return selector comparisons require **both** panels return k; the MTEB complete-bank audit is a separate, highly selected population.
- A `lo`/`hi` pair is the 2.5th/97.5th percentile of 1,999 common-coarser-proxy resamples holding all models/fitted folds/tuned settings fixed; coarse cluster draws preserve their original within-cluster proxy-group weight (a ratio statistic). Coarser clusters need not be independent; ranges describe sensitivity, not nominal population coverage, and do not include fit uncertainty. Intervals are absent when fewer than eight scorable coarser clusters. No upper95 budget or tail-band value is populated for inadequate ancestry support. `delta_q90` is the difference of Type-7 empirical group-MAE Q90s, not a quantile of paired differences. `random_spread.csv` describes panel-to-panel variation conditional on the same held-out fold and target block.
