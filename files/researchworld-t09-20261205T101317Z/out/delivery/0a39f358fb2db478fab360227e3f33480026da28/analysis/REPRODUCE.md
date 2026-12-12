# Reproducing the endpoint audit (CPU)

The published analysis is under `analysis/`, with `evidence/` containing the executed run specification, all case-level tables, all numerical summaries, the exact cluster enumeration, and resource logs. `SCHEMA.md` maps each numerical claim and exhibit input to precise keys and code functions; the exhibit renderer is separate. All outcomes and assignments are synthetic. No excluded study or citation trail was queried or encountered by the analysis role. The public data are used only for topology, not behavior or any treatment outcome.

## Environment and input

Use Linux x86-64, Python 3.11 (executed 3.11.2), CPU, and an empty environment. The exact Python dependency pins are in `requirements.txt`, tested via public PyPI in a new venv. If you obtained a Git checkout, install Git LFS and materialize the artifacts before verification (`git lfs pull --include='analysis/evidence/**'` from the repository root); a pointer is not a Parquet or CSV file. For the archive, check the payloads using the command below instead of creating a new Git repository.

```bash
cd analysis
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m gateaudit.graphs --data data
python -m gateaudit.tests
python -m gateaudit.verify --run evidence
```

`gateaudit.graphs` downloads the pinned SNAP ego-Facebook combined graph (`https://snap.stanford.edu/data/facebook_combined.txt.gz`; provider page `https://snap.stanford.edu/data/ego-Facebook.html`), verifies SHA-256 `125e84db872eeba443d270c70315c256b0af43a502fcfe51f50621166ad035d7`, checks the 88,234-line, 4,039-node simple undirected version, and has no account dependency. It is not redistributed. Source: Julian McAuley and Jure Leskovec, *Learning to Discover Social Circles in Ego Networks* (NeurIPS 2012); the dataset page gives source attribution and no explicit license. Network preprocessing and deterministic partitions are in `gateaudit/graphs.py`; SHA-256 of processed graph IDs and CSR structure is in `graph_stats.csv`. Original stable node IDs are retained in ascending order; graph evaluation excludes isolates, if any, before trial assignment; both graphs in a rewire comparison use the same exact degree vector and partitions. Synthetic graphs need no download. The simulated outcome functions use the frozen config, own arm and graph-derived dose(s). Additive noise is common to all potential assignments of a simulated finite population in one trial.

## Regenerate the measurements

```bash
mkdir -p replayed
cp evidence/run_spec.json replayed/run_spec.json
python -m gateaudit.simulate run --data data --out replayed --workers 4
python -m gateaudit.exact --data data --out replayed/exact
python -m gateaudit.summarize --run replayed --out replayed/summary
python -m gateaudit.mechanism_checks --run replayed --data data --out replayed/mechanism_checks
python -m gateaudit.verify --run replayed
python -m gateaudit.verify --run evidence --replayed replayed
```

The saved `run_spec.json` is the controlling main draw-count file, not a checkpoint with any outcomes; it verifies hashes of the four simulation/config files. To recompute it instead of copying it, run `python -m gateaudit.simulate freeze --data data --out replayed` on a clean directory; the disjoint pilot computes only the paired loss standard deviation to set replication, not directional results. Master seed 73254919; NumPy SeedSequence/PCG64 streams by graph key, split, trial index and stream purpose are established in `graphs.rng`, `simulate.STREAMS` and `simulate.arrays_for_trial`. Label and fold hashes can be compared row by row. Example cheaper regeneration of selected main cases: append `--graphs sparse1,dense1,snap --designs aligned --workers 3` to `simulate run`, then `verify --run evidence --replayed replayed` (only replayed shards compared). The experimental unit of uncertainty is the independent full trial on a frozen graph; node-level holdout within it is only a prediction loss, not independent sampling. Do not change the scientific interpreting keys without checking `SCHEMA.md`.

For an artifact-only read-back, `python -m gateaudit.summarize --run evidence --out reduced_again` validates and reduces the 33 published main shards without regenerating outcomes; `python -m gateaudit.verify --run evidence --reduced-again reduced_again` compares the regenerated summary tables. `gateaudit.verify` independently checks keyed headline values from raw cases and verifies the published shard and CSV checksums and denominator counts. Replay comparisons allow absolute `1e-8` and relative `1e-7` numeric differences across BLAS builds; count, keys, label/split hashes and applicability must match. The resource logs are observations, not deterministic expected outputs. `--smoke` is only a separate runtime stream and not valid evidence; `--subset-ok` is a development reducer option, not for a final run.

**Executed clean check.** Installed the pinned packages from public PyPI in a new virtual environment, downloaded and verified a new SNAP copy, and cloned the delivery afresh with Git LFS payloads. From that clone the verifier checked all 33 cells, the reducer reproduced all 21 scientific summary tables, and a fresh enumeration produced byte-identical SNAP exact Parquet and JSON files. Regeneration from assignment seeds through outcomes and fits was also checked for the original full `sparse1/aligned`, `dense1/aligned`, and `snap/aligned` main shards (three of 33; not a claim that all fits were recomputed in the clean environment). All fields agreed at the declared tolerances. Three-shard regeneration took 2m05s wall (~4m24s CPU), full reduction 55s wall, clean exact replay 6s wall. Logs: `evidence/logs/clean-{regenerate,reduction}.log`.

The revised C2/C3 mechanism addendum can also be regenerated alone from the published, frozen cases: `python -m gateaudit.mechanism_checks --run evidence --data data --out mechanism_checks_again`. It computes nested rank and conditional diagnostics on exactly the hashed SNAP/unit and dense1-rewired/aligned trial indices; reconstructing the recorded responses for verification does not change or replace any fits. It also checks four paired tail endpoints and scores on the original splits, actual changed endpoint weights, an explicit fixture, and the exhaustive-risk tie allowance. `gateaudit.verify` automatically validates the addendum when present. The executed calculation used the clean pinned environment and fresh-clone cases, one CPU (see `evidence/logs/mechanism-checks.log`).

## Resource use and deviations

Hardware for the original analysis: Intel Xeon Gold 6230 CPUs, x86-64, no GPU. Four simulation jobs ran with 2–3 CPU workers and 4096 MiB allocated per job; one BLAS thread per process. Job wall time ranged from 3m24s to 7m27s; submission/queue delays are separate. The four jobs consumed approximately 42.2 CPU minutes using Bash `time` (user+system), including graph preparation and export. Exact enumeration took 10s end-to-end and about 10 CPU seconds; the full reducer took 75s wall and about 60 CPU seconds. For a 4-worker clean replay allow about 15–25 minutes depending on scheduling and CPU contention, plus environment install/download; serial allow 45–60 minutes. These are planning estimates, not observed end-to-end time on a 4-worker machine. Original jobs reported per-worker high-water RSS in `summary/resources.csv` (not machine peak); a 4–8 GiB memory allocation is sufficient for the demonstrated worker configurations. `evidence/logs/` includes both failed original launches (`/usr/bin/time` missing; no observations reused) and successful runs with Bash builtin `time`. A development LASSO coordinate-descent path issued warnings; before main runs, it was replaced by a KKT-checked LARS path with independent numerical fallback. All timing is job-local; preparation, exploratory smoke tests, package install, file transfer and subsequent replay are not part of the main CPU subtotal.

No main simulation cell was dropped or substituted. `outcome_draws` is precisely 1536 of 4096 design draws in every graph/design cell, as determined by the disjoint pilot. Public aligned exhaustive endpoint-means/fallback validation was specified before inspecting main outcomes; it is supplementary and generates no outcomes. SNIPE only under unit Bernoulli by design. Coverage with the wrong map is outside the model, even if empirical coverage looks good. Report unavailable exposure-based ratios and extrapolation fits explicitly. The frozen graph metadata's projection sign label is corrected by the reducer (SCHEMA); the outcome generator and all fits are unaffected. Equal independently computed spline endpoints on strict no-hit assignments are compared with a documented tolerance because matrix batching can round at the last bit; same outcomes and same splits are deterministic.
