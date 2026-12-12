# Reproduce the fixed-frame interval experiments

The experimental unit is one ordered, uniform simple-random audit without replacement in one fixed finite frame. `config/final.json` is the producer lock (16 cells, 12 arms; fixed seeds and draw counts, accepted software/asset digests, and disjoint pilot). Read [PROTOCOL.md](PROTOCOL.md) for the estimands and decisions and [CERTIFICATION.md](CERTIFICATION.md) for why the **deployed** exact rules protect coverage and what was independently checked. Repeated audits are hypothetical evaluation draws, not repeated labels provided to an estimator.

## Setup and commands

Use Python **3.11.2**, x86_64 Linux, CPU only. From this directory (`experiment/` in the paper bundle):

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
git lfs pull                      # if using a Git clone; unnecessary with materialized release files
./reproduce.sh replay ./work-replay
```

Use the necessary official PPI files and the pinned author R source with `python3 -m auditstudy.data ./work-full/data`. It fetches only `forest.npz` and `galaxies.npz` using the pinned Drive IDs in the v0.2.3 loader, plus the pinned `hyperMCI.R` file, with SHA-256 checks. Both original datasets downloaded successfully; no contingency or replacement frame was used. Benchmarks do not establish coverage for nonrandom field labels or wider populations. The benchmark arrays, external R source and any independently distributed external assets are not redistributed. The frozen task's withheld article and derivative material were not sought or encountered by the analysis workflow; this used the supplied method sources and named WSR and hyperMCI references only.

For full regeneration, install R 4.2.2 Patched (reference version `4.2.2 Patched (2022-11-10 r83330)`), or use the supplied non-root installation wrapper on Debian 12 x86_64:

```sh
PYTHONPATH=. python3 tests/bootstrap_debian_r.py ./work-r
AUDIT_RSCRIPT="$PWD/work-r/Rscript" AUDIT_JOBS=4 ./reproduce.sh full ./work-full
```

With an installed matching `Rscript` on `PATH`, omit `AUDIT_RSCRIPT`. An alternate installation that returns different integer tables must not masquerade as the pinned native comparator: run the size-only comparison and certify separately against the recorded table hashes. No paid APIs, training, GPU, or R package installation is necessary. Held scientific versions are checked at execution, including numerical libraries. Set `AUDIT_JOBS=1` if slower CPU quota is needed; workers set single library threads. Model no run-time comparisons as scientific evidence: benchmark wall timings include process load effects and warm recorded methods, while R environment/setup and native table construction have separate costs. See `results/validation/` for execution records and the planning/realized budget distinction.

Optional independent checks and drift troubleshooting:

```sh
PYTHONPATH=. python3 tests/check_exact.py --data-dir ./work-full/data --table-dir ./work-full/tables
PYTHONPATH=. python3 tests/check_release_guards.py results/draws config/final.json
# Internally used skill checks (requires the separately installed experiment skill package):
PYTHONPATH=. python3 tests/portable_audits.py --config config/final.json --draws results/draws \
  --skills /path/to/skills --out ./work-replay/portable_checks.json
```

`replay` regenerates analysis summaries from all released paired draw records plus the hash-verified frame inputs, without fitting the interval procedures. `full` runs the pinned method setup, fixtures, confirmed SRS draws, fits and scores all arms, then compares regenerated results to the deliverable. Outputs install no private paths. Timings and wall-dependent hashes are not expected to repeat. If a compute job stops, preserve valid complete shards, quarantine partial/corrupt shards and rerun the same command (same fingerprint, output directory and cell selection). A changed scientific pipeline needs a new lock and independent confirmatory stream.

## Data and result lineage

| Path | Meaning and producer |
|---|---|
| `config/cells.json`, `config/final.json` | Independent planned roster, code/data hashes, fixed seeds/counts, pilot sizing and error budgets. `aborted-v1.json` is a retired lock, not an evaluation artifact. |
| `results/draws/<cell>/<start>-<stop>.npz` | Complete atomic draw-level records from `run.worker`. `rep` is inclusive start, exclusive stop; `idx` is the original ordered row IDs; `bin_counts=[m0,m1,x0,x1]`; `fit[:,:,:]` contains lower and upper **count** endpoints and unclipped **fraction** point estimate (NaN for exact methods or undefined stratified means); `truth` is integer `K`. `cover`, `below` (`upper<K`) and `above` (`lower>K`) are logical. `flags` is the bitmask below. `nodes`, `ns`, `setup_ns`, `warm_ns` are diagnostic counts or nanoseconds. Array method axis is exactly `config/final.json.methods`. Computational artifacts are not HMC or bootstrap independent units. |
| `results/shard_ledger.csv` | Validated shard identity, digests, exact case ranges and setup/warm durations. Nominal cases predicted from the lock not inferred by row count. |
| `results/cells.csv` | Audit frame information (`M,n,K`, two bin counts, row eligibility version/hash and score ties), final paired draw counts, signed raw score covariance, between-bin and raw explained variance from fixed frame moments (divisor `M`), raw/binned unclipped point-estimate MC variance and ratio. `analyze.summarize`. |
| `results/methods.csv` | All 16 × 12 method-cell summaries: interval width in **prevalence fractions**, all-draw coverage/miss counts/rates and Wilson MC limits, point-estimate moments, status counters, and warming-adjusted evaluation timing. `analyze.summarize`. `numerical_widening_possible` is a possible **ideal-width change** flag (`AMBIG|CAP`), not observed numerical inflation. `full_fallback` counts actual fallback branches, separate from legitimate full feasible widths (`full_feasibility_count`). |
| `results/contrasts.csv` | All 16 × 13 planned contrasts: `method_a` minus `method_b` (positive favors B), paired t MC limits, and four primary one-sided 98.75% upper bounds; relative gain divides by mean A width and uses joint paired bootstrap percentile limits. Sensitivity carves out *no* draws: observed widths are substituted by `[0,(M−n)/M]` for flagged arms. `analyze.interval`, `analyze.summarize` and `analyze.bootstrap`. |
| `results/tables/`, `results/validation/` | Size-only exact table inputs and all-total native coverage audit, actual run records, oracle fixtures and delivery checks. `hypermci.setup`, `hypermci.certify`, `tests/`. |

Bit flags in `hg.py`: 1 ambiguity, 2 profile cap, 4 crossed fallback, 8 empty sampled bin on the stratified path, 16 constant-score branch, 32 singular Wald tuning, 64 empty betting inversion fallback, 128 Wald variance undefined/full feasibility. Bitmask fields may overlap and are not counts of mutually exclusive categories. No-flag discreteness (statistical conservatism), numerical ambiguity or cap, and design exceptions are distinct. In the primary contrast, infer over draws from the same fixed audit frame; do not interpret a bootstrap interval as a new-frame result.

### Result-to-method pointers for the manuscript

`data.partition` implements the score-only inclusive low cut and frozen bin tie policy. `run.Panel.work` implements the only method interface and matched inputs; `run.worker` accesses `y[idx]` and does not read frame truth for scoring until the fit objects exist. `run.validate_shard` and `analyze.summarize` rejoin atomic identities and replay ordered draws/bin counts. `hg.fit_strata`/`solve_lower`/`profile`/`prob`/`separated` implement the local/full/rectangle HG rules, `hg.marginal_interval` the ordinary HG boundaries. `hypermci.setup` directly runs pinned `CI_interval` and `hypermci.certify` independently checks true coverage at every hypothetical `K`. `bet.frame_info`/`prepare`/`test_direction`/`bet_fit` implement the range, variance sequence, prefix crossing and discrete endpoint logic for raw and same-bin betting. `wald.fit_component`/`shift`/`clip`/`strat` implement approximate point and residual-variance estimates, finite-population correction and fallback. Formula conventions and ambiguity semantics are in the protocol and certificate. Only frame-level `analyze.summarize` assembles final diagnostics; display-generation scripts live in the paper bundle’s `figures/` and consume these CSVs without fitting intervals.
