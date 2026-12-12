# Benchmark-panel experiments

`PROTOCOL.md` locks the cohort and primary contrasts before scoring. The artifact includes a documented-link subset sensitivity, a numeric-key, language and evaluator-version audit, size-matched inner row-vs-group cross-fitting, ridge decoder, unclipped gain and proxy-sibling/support diagnostics. The mapped links are not exhaustive lineage, and matching numeric keys or evaluator versions does not establish identical evaluation protocols. The individual model results are embedding evaluations, not generative LLM results. MTEB task main-score comparability across evaluator versions is not established. The [0,1] outcome inclusion and clipping rule is a selection convention, not an assertion that every metric has that natural range: Spearman correlations can be negative.

## Reproduce
Run all commands below **from `experiments/` in the delivered repository** (`cd experiments` from the delivery root); in the standalone experiment repository, use its root instead. Python 3.11.2; numpy 2.4.6, pandas 3.0.6, scipy 1.17.1, pyarrow 26.0.0. Internet is needed only for the frozen inputs. On this CPU host the MTEB experiment took about 48 seconds elapsed after parsing; OLL took about 582 seconds elapsed, each using one effective CPU. A measured parser run took 49.3 seconds and 352,520 KiB peak child RSS; the metric audit took 17.5 seconds. Approximate end-to-end elapsed time is 15–30 minutes sequentially plus download, an estimate rather than a timed end-to-end run; auxiliary checks and their peak memory were not individually profiled. The main jobs were capped at 8 GiB; their actual peak RSS was not recorded. In the measured working copy, `data/`, `outputs/` and three `seedruns/` occupied 506, 95 and 49 MiB respectively, including cached/reconstructed copies, excluding the Git history and Python environment. The source downloads total about 379 MiB; do not commit the archive.

```
mkdir -p data
curl -fL -o data/mteb.tar.gz https://codeload.github.com/embeddings-benchmark/results/tar.gz/6dabbcc68c28ea5f180ce7df79347b3ca9cc6383
curl -fL -o data/oll.parquet https://huggingface.co/datasets/open-llm-leaderboard/contents/resolve/9c09a7cae43334062a82cb164f2ef255013dafa2/data/train-00000-of-00001.parquet
sha256sum data/mteb.tar.gz data/oll.parquet
python parse_mteb.py
python test_experiment.py
# Reconstruct OLL truth in a separate workspace from the pinned parquet:
python reconstruct_oll.py reconstruct data/reconstructed_oll
# Restore truth locally before recomputing summaries from shipped outputs:
cp -a data/reconstructed_oll/. outputs/oll/
python experiment.py mteb
python summarize.py mteb
python audit.py mteb
python experiment.py oll
python summarize.py oll
python audit.py oll
python matched_control.py mteb
python matched_control.py oll
python ridge_baseline.py mteb
python ridge_baseline.py oll
python gain_diagnostic.py mteb
python gain_diagnostic.py oll
python support_audit.py mteb
python support_audit.py oll
python metric_audit.py
python task_inventory.py
python linked_sensitivity.py mteb
python linked_sensitivity.py oll
python version_sensitivity.py
python budget_band.py mteb
python budget_band.py oll
python selector_baselines.py mteb
python selector_baselines.py oll
python probe_ablation.py
python contrast_audit.py mteb
python contrast_audit.py oll
python operational_compare.py mteb
python operational_compare.py oll
python cohort_audit.py
# Additional post-hoc split/rotation seeds:
python seed_replay.py 20261205
python seed_replay.py 20261206
python seed_replay.py 20261207
python seed_summary.py
```
The additional seed jobs take roughly 40 seconds each on the recorded host; they are post-hoc sensitivity analyses, not independent data sets. Each `seed_replay.py` invocation now runs `summarize.py` and copies the regenerated cases and summaries to `outputs/mteb/seed_<seed>/`; `seed_summary.py` collates these regenerated `primary.json` files. A full three-seed rebuild reproduced the archived summary CSVs byte-for-byte and every previously reported JSON field exactly. Its initial checksum wrapper exited nonzero only because `summarize.py` had since added the row and blocked H1 interval fields; those newly generated fields are now included in the archive. Running `experiment.py oll` locally recreates source truth values; run `python reconstruct_oll.py redact` before redistributing outputs.

Downloaded archive SHA256 `84773e577197630206eacc1790c5fd793d21393b698f6562b0a8f0a1ea31002f`; OLL parquet SHA256 `f13a7061e63133bc8745d89f8c7a56148584940ede22d3b27e21cad1e078dca5`. MTEB upstream is CC0; the OLL dataset card does not declare a dataset licence. Shipped OLL case files retain predictions and row/task identifiers but omit truth columns, the raw score matrix, and both per-cell absolute errors from the residual comparison (which together with two predictions would reveal truth). The per-cell gain decomposition and per-proxy-group loss files are also withheld: a gain decomposition can be joined with predictions to reveal a score, and many proxy groups contain one model. Suite-level summaries remain. The command sequence above regenerates the withheld outcome-dependent cases and group-level files locally after fetching the pinned source; run redact again before redistribution. `reconstruct_oll.py` deterministically rehydrates the truth from the pinned source by row index and task index, validates row IDs against rows.csv (which contains SHA strings), and produces a separate local directory, restoring both per-cell residual-comparison errors from the rejoined truth. One retained row has an empty SHA, so row order plus the pinned source is necessary in addition to SHA; SHA alone is not a unique join. To re-redact after rerunning experiments, use `python reconstruct_oll.py redact`. `parse_mteb.py` streams the archive and records source values outside [0,1] in data/out_of_range.csv (341 files across the full snapshot). No such excluded value occurs in retained model versions on the 30 retained tasks; however, the score-based eligibility rule can change version/roster selection and unobserved outcomes may be negative. `task_inventory.py` reports observed task language and matching numeric keys, which are not definitive protocol validation. `experiment.py` produces matrix, rows, task roster, panels and per-case truth/prediction files; `summarize.py` builds `family_metrics.csv`, `summary.csv`, and `primary.json`; `audit.py` refits and checks sampled held-out predictions; `test_experiment.py` checks covariance, masks, fold grouping, and the unclipped update identity on synthetic data. Seed 20261204 plus deterministic SHA-256-derived sub-seeds. Uncertainty resamples proxies, not independent training datasets, so confidence intervals condition on these overlapping fits. Separate train/test splits only imply separation of publisher groups, not model lineage. `matched_control.py` pools row losses within group over validation folds before normalization; the earlier, differently weighted control was withdrawn. `ridge_baseline.py` tunes regularization within proxy-group historical folds and uses fixed selected panels; `selector_baselines.py` implements in-house centrality and correlation coverage. `budget_band.py` bootstraps group-resampled maximum centered deviation over tested budgets (one-sided 95% conditional band), not training-set uncertainty. `linked_sensitivity.py` fits and scores only source-linked rows with matched training counts; its `siblings` field counts observed train rows in the same component, not independent verification of model weights. `probe_ablation.py` keeps the same all-returned rows and target cells under two artificial probe-removal patterns. `operational_compare.py` supplies descriptive per-policy operational losses, no-query references on the same residual cells, support and panel composition; different policies have different scored targets, so those policy averages are not common-target effects.

Outputs under `outputs/mteb/` and `outputs/oll/` are real-data runs and can be independently audited; baseline and scope limitations above still apply. `inputs/*-mapping.csv` and `inputs/mteb-edges.csv` are independently supplied score-blind metadata maps from idea-repo lineage/README.md at revision 88ca436. Linked-subset sensitivities restrict both training and testing to rows with supported metadata links; these declarations do not prove absence of other ancestors. An earlier OLL graph incorrectly used the `(Merge)` sentinel as a parent, inflating the linked cohort; that analysis and its files were withdrawn and replaced by these maps. Fixed-target `summary.csv` averages row, then rotations/random paths, then group; operational targets and coverage differ by panel and k. Percentile bootstrap intervals and absolute tail contrast are in `primary.json`, in score units 0–1. In an initial OLL job, converting its read-only Arrow array in place failed; the script was fixed with a copy and rerun. No failed output was used.
