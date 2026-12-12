# Reproduce the study

Run commands from the repository root (the directory containing `analysis/`). CPU only. Use CPython 3.11.2 on Linux with the pinned packages listed in `analysis/requirements.txt`. The scripts were run with one BLAS and one OpenMP thread per process; keep these settings in replication. No external model APIs or live evaluation platforms were used to compute results.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r analysis/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
DATA=analysis/data
OUT=analysis/regenerated
python3 -m analysis.data --data "$DATA" --download
for part in native common clean balanced ridge restricted; do
  python3 -m analysis.run_audit --data "$DATA" --part "$part" --out "$OUT/audit/$part"
done
for part in arena mt_human mt_gpt common_human common_gpt bootstrap_arena bootstrap_mt; do
  python3 -m analysis.run_uncertainty --data "$DATA" --part "$part" --out "$OUT/uncertainty/$part"
done
python3 -m analysis.calibrate --out "$OUT/calibration"
python3 -m analysis.arena_ablation --results "$OUT" --out "$OUT/checks/arena_ablation.json"
python3 -m analysis.verify_results --results "$OUT"
```

For a confidence-procedure-only check, `python3 -m analysis.run_uncertainty --refresh-mc-intervals "$OUT/uncertainty"` recomputes only the two-sided envelope and separate upper-only columns from the stored definite and ambiguous counts; it does not re-simulate. Re-run `analysis.verify_results` afterwards to regenerate the artifact hashes. The supplied Parquet outputs in `analysis/results` use Git LFS (`git lfs pull` when necessary). Verify the delivered copy with `(cd analysis/results && sha256sum -c checks/SHA256SUMS)`. The byte manifest includes run metadata with elapsed timings; do not expect wall-clock fields or Parquet binary files to be invariant across different platforms/writer versions. Use `analysis.verify_results` and compare keyed results (numeric tolerances for fits) for an independent regeneration. Presentation scripts use the verified run outputs; see `figures/README.md` for figure/table-to-script mapping in the integrated delivery. `RESULTS_SCHEMA.md` gives entry points for every analysis block and the signs, units, status enums, and lookup keys.

## Data

| Local raw file (ignored, downloaded under `analysis/data/`) | Public dataset snapshot and source file | SHA-256 |
|---|---|---|
| `arena.csv` | [LMArena Arena human preferences 55k](https://huggingface.co/datasets/lmarena-ai/arena-human-preference-55k/tree/18c298340948c0e7f7727399fd459cca6ce0ca6f), commit `18c298340948c0e7f7727399fd459cca6ce0ca6f`, `train.csv`; publisher lists Apache-2.0 | `0692154aaf20fc6649090c3f49b6b5dd1e693a765ecb5f0856ae0da5946f5be2` |
| `mt_human.parquet` | [LMSYS MT-Bench human judgments](https://huggingface.co/datasets/lmsys/mt_bench_human_judgments/tree/f7d2896d2cc5d80f8b55c2bbc722613555233c25), commit `f7d2896d2cc5d80f8b55c2bbc722613555233c25`, `data/human-00000-of-00001-25f4910818759289.parquet`; publisher lists CC BY 4.0 | `4877bc46a40929f4082c3c79593700fb897b1d6c7f4c473032694a01322f5769` |
| `mt_gpt.parquet` | Same MT-Bench commit, `data/gpt4_pair-00000-of-00001-c0b431264a82ddc0.parquet`; published adjudicated labels, same listed terms | `57068327ffb5f8fddb15fedbbfe40b26fe862da2326331e5cf64a42320a00e71` |

Source attribution: Chiang et al., “Chatbot Arena: An Open Platform for Evaluating LLMs by Human Preference” (ICML 2024); Zheng et al., “Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena” (NeurIPS Datasets and Benchmarks 2023). Consult the upstream records and manuscript for attribution/context; this project does not relicense or distribute the original data. Our SHA pins and validation do not require loading the Arena prompt or response columns. Exact MT same-answer verification processes the two oriented conversation columns transiently; no texts are copied into the output. Arena has `winner_tie` as a single field, so we cannot stratify those ties into upstream categories or recover stable voter/user or prompt-cluster IDs from this release.

## Seeds, settings and measured runtime

- Main λ = 1, sensitivity 0.1 and 10, summed ridge BT and equal weight per retained row. Requested nominal percentages are 0, 0.1%, 0.25%, 0.5%, 1%, 2%, 5%; code uses scaled integer arithmetic for floors. Each distinct integer budget is measured once. Native first place vs all challengers and each adjacency within the top five; all fifteen native GPT dyads additionally audited. The primary human label draw is index 0 of 100 uniform independent in-cell selections made with NumPy `default_rng(481711)` and inherited on both sensitivity schedules. One fixed min-count-per-dyad thinning uses `default_rng(917341)` without label input.
- Optimizer: `bt.BT.fit` damped Newton from a deterministic baseline/previous fit; tied fit merges parameter coordinates without halving the original penalty. Uses max 65 Newton iterations and a scale-aware residual and roundoff guard, not a formal floating interval package. Strict label-edit witness checks use exact balance/zero-root identity where applicable or guarded numerical fits, with a separate `scipy.optimize.root` implementation on the reconstructed best witnesses. `audit.Auditor.pair` uses shared budget anchors for static/arithmetic/batched-adaptive heuristics, including the certified lower-endpoint neighborhood and arithmetic sufficient threshold when within the search cap (thus the exact oracle size on balanced benchmarks), plus method-specific candidate thresholds/local refinements; proposals and numbers of solves are logged. The balanced benchmark tests whether the proposed edit sets achieve reversal at the known exact size, not whether a blind search identifies that size at equal computational effort. Direct is a solved restricted family. Optional min-cost flow optimizes a restricted family and is a fallback when grid slack remains (broader in restricted rejudging). Neither refinements nor flows are an exact general solver; do not infer inability to reverse from a missing witness.
- Calibration RNG `127018` (synthetic schedules) and `127019` (label permissions); 7 designed fixtures plus 48 seeded tiny schedules. Exact DP by integer sufficient-score state, independently solved refits for those scores and 65-digit reevaluation on near-zero cases, plus exact-refit one-step greedy.
- Monte Carlo RNG entropy `[1589689, dataset_index, k, stream_index]`, dataset order Arena, MT human, MT GPT, common human, common GPT; stream index 0 for A and 1 for paired B/C. 2,000 trials per nonzero evaluated integer budget/law, reuse joint fits across decisions. Bootstrap `SeedSequence([4872691, 0])` for Arena IID row frequencies; `SeedSequence([4872691, 1])` for common MT paired question frequencies. Each uses 2,000 replicates; human-selection variability is a different analysis and not mixed with bootstrap uncertainty.
- Measured per-part wall times are stored in `analysis/results/**/run.json`; input reads and digest checking are included in data jobs. Native audit about 37 seconds, 100-draw common/clean/balanced audits about 134–145 seconds each (separate jobs), ridge about 85 seconds, restricted about 4 seconds, individual stochastic/bootstrap jobs about 6–29 seconds, exhaustive calibration about 16 seconds. The delivered per-part times sum to about 11.2 minutes (672 seconds); this is a serial-equivalent sum of measured part wall times, not observed end-to-end elapsed time or CPU-hours. Actual submission allowed independent parts to run concurrently. Network transfer, verification, and document/figure work are excluded. Timings are workload observations on the hosted CPU, not controlled benchmarks of the individual witness methods.

### Worker allocation

Research runs used the shared `local-compute` Linux x86_64 CPU container resource, with no GPU. These are the recorded scheduler **allocations**, not a measurement of peak memory, minimum memory required, or hardware benchmarks. Individual CPU make/model and peak RSS were not captured with the runs.

| Job group | Allocated logical CPUs | Allocated memory |
|---|---:|---:|
| Native audit; full common, no-inconsistency common, and balanced common audits (one job each) | 1 per job | 1,400 MB per job |
| Ridge sensitivity (delivered run) | 1 | 1,500 MB |
| Restricted recorded-label audit | 1 | 1,500 MB |
| Exhaustive synthetic calibration | 1 | 1,200 MB |
| Five Monte Carlo parts and two bootstrap parts | 3 for the shared job | 2,400 MB shared, at most three one-thread processes at once |

## Evidence boundaries and execution notes

The registered priority gates were met at winner/focus level without changing the grid; some non-minimizing Arena challengers, some matched high-budget contrasts and restricted cases remain unresolved. A right-censored upper endpoint is retained as such. The two tie concepts (recorded tie label vs exact equality of fitted scores) are distinct. A balanced thinned schedule changes the observed mix of questions/turns, even though it is chosen without labels. Bootstrap resampling changes exposure and is not audited with the balanced oracle. Arena-vs-MT differences are descriptive, and the matched MT result compares these two recorded label streams, not populations of judges or model quality. System-level or online manipulation was neither performed nor simulated.

A duplicated ridge CPU submission resulted from a launcher timeout; both runs succeeded with the same per-case computation, and the shipped `run.json` records the delivered run. No withheld work was accessed in the execution of this analysis; no literature search was used for the computations. The research used LLM assistance for drafting, code implementation and interpretation; results were generated by executed programs and checked against the data and proofs.
