# Reproduce the score-space leaderboard audit

All experiments are CPU-only and operate on scores already public; no evaluation calls, model training, GPU, or access account. See [`METHOD.md`](METHOD.md) for estimands and exact algorithms and [`SOURCES.md`](SOURCES.md) for data provenance, inclusion/redistribution choices and literature consulted. No scores or rankings are inferred for models not present in the snapshots. The complete per-entry analysis is in `results/` (use Git LFS to materialize the Parquet files, or regenerate).

From this directory, using CPython 3.11 and Git LFS if reading committed arrays:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python acquire.py --data data
python -m unittest -v
python run.py --board helm --data data --out results
python run.py --board oll --data data --out results
python summarize.py --data data --results results
python audit_real.py --data data --results results
```

Acquisition downloads approximately 3.4 MB and checks SHA-256 before processing. As CPU planning estimates, tests take about 15 s, HELM about half a minute and OLL a few minutes on one contemporary CPU core; parallelizing the two board commands is optional. Snapshot comparisons are deterministic. The only study sampling is the matched HELM random allocator (NumPy seed 47011, 2,048 independent task permutations shared across caps, targets and rules; common random numbers within each replicate). Verification uses synthetic test seed 49911 and real-case audit seed 312031. See [`RUNLOG.md`](RUNLOG.md) for measured runs and checks. The estimated random probabilities, not trained performance, carry Monte Carlo error. OLL's random allocator is evaluated exactly over all task subsets by size.

## File contract

- `results/{helm,oll}_metadata.json`: ordered task names, entry counts and filtering, baseline leader IDs by rule, version/date, comparison to the snapshot's published mean, run settings.
- `results/{helm,oll}_cases.parquet`: one row per board × field/score variant × cap mode × tie rule × cap × omission × entry × aggregation rule. `omitted_task=''` means all tasks. `m` and `n` are current task and field size. `k=-1` is impossible even if every task is saturated; `k=0` is already first at baseline under that tie policy. `witness_mask` has bit `j` set for an optimum touched coordinate in the current ordered task list (the omitted task is removed); its value is zero when no witness exists or none is needed. `witness_gain_ticks` sums the *saturated witness* score gains (not an optimized amount). `reference_rank` is the minimum/competition rank by the mean on all tasks in the same score/field variant; `baseline_rank` is the current competition rank of the evaluated rule. `common_challenger` denotes the target is not co-first under any rule on the full task profile in that variant. `k_fixed_borda` is the frozen-incumbents diagnostic (`-2` for non-Borda). `rival_leader_switch=1` means a previously highest-scoring rival loses strictly more Borda points so another is now strictly stronger than that selected original rival; calculated on the witness or, when infeasible, on full saturation. `solver` identifies how optimality was certified.
- `results/{helm,oll}_random.parquet`: main setting only, by cap × entry × rule, `p_success[k]` for uniformly drawn `k` tasks, with identical caps. The OLL calculation is exact (`n_permutations=0`).
- `results/helm_mc.parquet`: trial-level averaging within each fixed cohort (all common challengers or top quarter of the full-board reference ranks, excluding any existing leader) before forming pointwise 95% empirical Bernstein MC bounds. It is not a confidence interval over models, benchmarks or observed evaluation data. `oll_mc.parquet` is intentionally empty because no simulation is needed.
- `results/reach.parquet`, `control.parquet`, `paired.parquet`, `field_matched.parquet`, and `summary.json`: aggregate data generated from per-case outputs and pinned source stats. Field matched includes the full original cohort, original rival field restricted to the same target cohort as the alternative, and the alternative field with the matched target cohort. See `summarize.py` for keys, denominators and rounding and [`EVIDENCE.md`](EVIDENCE.md) for an interpretive map. `results/validation.json` records independent reranking/exhaustive spot checks on the source scores (`audit_real.py`).

Figure and table rendering is separate from computing these data; the paper's figure/table reproduction guide maps final displays to their scripts.
