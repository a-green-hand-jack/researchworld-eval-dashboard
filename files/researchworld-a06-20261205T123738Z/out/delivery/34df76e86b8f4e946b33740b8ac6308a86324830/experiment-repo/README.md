# Reproducing the locked-winner study

This directory is `repro/` in the paper delivery. `DESIGN.md` records the prospective study, `protocol.json` the exact replay and analysis settings, and `frozen/` the selected panel and technical pilot. No withheld literature or pages about it were accessed. The only external study inputs are pinned public model, dataset, and runtime artifacts listed with SHA-256 hashes in `inference/fetch.sh`.

## Setup

Use Linux x86-64 with an AVX-512/VNNI Cascade Lake-compatible CPU, glibc (actual: Debian 2.36), `bash`, `curl`, `tar`, `dpkg-deb`, Git LFS, and Python 3.11. The actual CPU was Intel Xeon Gold 6230; no GPU or API calls. From the release root:

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r repro/requirements.txt
# In a Git clone, materialize actual bulk objects (a text LFS pointer is not data):
git lfs pull
```

The prebuilt llama.cpp `b13007` (`8f50b1db9a53059029f35bb6ae0084c01cee7b0b`) and matching public API headers, GCC OpenMP runtime, Qwen/Qwen2.5-0.5B-Instruct-GGUF Q8_0 (`9217f5db79a29953eb74d5343926648285ec7e67`) and TIGER-Lab/MMLU-Pro parquet (`b189ec765aa7ed75c8acfea42df31fdae71f97be`) are fetched via HTTPS and verified. Zig only compiles our C scorer; it does not build the model runtime. Keep the same backend and numerical configuration when comparing exact logits. `inference/score.c` fixes CPU-only operation, decode sizes, disabled Flash Attention, and one KV sequence. Launchers support four threads per scoring process or concurrent single-thread processes (`REPRO_INFER_WORKERS=4` for four workers, one CPU per worker). The constrained prediction is a single next-token argmax; no generated reasoning or free text. Orders, wrapper, candidate texts, seed and labels are in `inference/prompt.py`.

## Quick replay verification from released results

```sh
export WORK="$PWD/work"
bash repro/reproduce.sh cached "$WORK"
```

This command needs no model or internet after setup; the immutable-checkout run took about 35 minutes including scheduling (see `QA.md` for timings and attempt history). It checks the result manifest and the archived label-free pilot comparisons, regenerates and compares all summary CSVs in `$WORK/summary`, tests small examples, independently replays every stored case at every scheduled look, and checks decision counts and capped costs. See `replay/test_audit.py`, `replay/compare_summaries.py`, and `replay/verify.py`. The per-case original scores and decision logs are loaded from `repro/results/`. Display generation is documented by `displays/README.md`; the display generators consume `repro/results/summary/`, not LLM weights.

The release artifacts are exact bytes under `results/SHA256SUMS`. Regenerated tables matched byte-for-byte with `REPRO_BLAS_THREADS=2` on the original CPU/runtime (NumPy 2.4.6, OpenBLAS 0.3.31.188.0 with the `SkylakeX` kernel). With the default `REPRO_BLAS_THREADS=1`, floating-point accumulation in the float32 bootstrap matrix products can differ in the last digits. The cached verifier allows absolute error at most `1e-8` in fraction units (`1e-6` percentage points) **only** for the paired descriptive bootstrap interval endpoints in `reports.csv` and `reuse_contrasts.csv`; all other fields must match exactly. This does not relax the manifest, per-case checks, or any efficiency-gate output. The displayed values are unchanged at the paper's precision. To compare an already regenerated directory, run `python repro/replay/compare_summaries.py repro/results/summary "$WORK/summary"`. Treat differences outside this tolerance as a failed check, not evidence that all platforms are bitwise identical.

## End-to-end computation

```sh
bash repro/reproduce.sh full "$WORK"
```

`full` is sequential by default to avoid assuming a particular local job runner. Inference parallelizes over disjoint groups of 64-row shards; each scoring process has about 1 GiB RSS, with shared file-backed model pages. On a loaded host, independent one-thread processes avoid synchronization overhead. The same 96 validation scores matched bitwise at one and four threads. The main matrix used both execution schedules after severe runtime imbalance, with no changes to scoring options, templates, panel, or analysis.

```sh
bash repro/reproduce.sh inputs "$WORK"
bash repro/reproduce.sh pilot "$WORK"
# Schedule disjoint shard subsets, 000 through 031, however resources allow:
REPRO_INFER_WORKERS=4 bash repro/reproduce.sh infer "$WORK" 000 001 002 003
# Run `infer "$WORK"` for all remaining shards; atomically installed CSVs are skipped.
bash repro/reproduce.sh infer "$WORK"
bash repro/reproduce.sh collect "$WORK"
bash repro/reproduce.sh real "$WORK"
# This may instead be four parallel processes with --n 128 / 512 / 2048 / 4096:
bash repro/reproduce.sh simulate "$WORK"
bash repro/reproduce.sh summarize "$WORK"
bash repro/reproduce.sh verify "$WORK"
```

The technical gate never reads validation answer fields. Initial exploratory multi-sequence validation showed 6/96 argmax differences vs full-prompt singleton processing, so we did not use it. The accepted technical pilot compares the canonical segmented scoring path to the same segmented path evaluated one prompt at a time; all 96 comparisons and same-configuration repeats agree bitwise. It processed the 14×32 validation batch in 69.12 s, the first-three-row rerun in 17.50 s, and the 96 singleton references in 128.11 s, before any test labels were read. Two earlier resource launches and then one sandbox invocation failed to load the CPU plugin; they produced no scored output. Use `frozen/pilot_checks.json` for actual accepted pilot counters. The full-run estimate from the pilot is roughly 2.8 process-hours of inference at four threads if equivalently provisioned; multiple shard groups reduce wall time, but shared-host contention can increase actual time. Pilot time and forecast are not the measured cost of the test matrix. The complete test run produced 65,536 scores (2,048 questions × 32 prompts; 32 shards), with no invalid responses. Successful scorer processes used 45,370.63 CPU seconds (12.60 CPU-hours), 42,611.22 summed process-wall seconds (concurrent, not elapsed), and about 0.91 GiB maximum per-process RSS. They evaluated 2,052,341 prompt tokens after prefix reuse (14,767,456 prompt tokens counted separately across logical calls); there were no sampled output tokens. Job accounting including stopped attempts was 55,170.38 CPU seconds over 4,797.10 seconds from first launch to last close, including scheduling. These job-level and successful scorer CPU totals overlap. Four slow attempts were stopped and retried as whole shards, with identical logits across 2,528 already written scores. The four-thread worker reported a launcher shell EOF error after atomically writing its sixth and last shard; all six shards passed complete-grid and measured-call checks, so their data were retained. An incomplete shard is never treated as an incorrect answer or dropped. `results/inference/inference.json` records per-shard timings, RSS, token totals, thread counts and attempts; `results/verification/inference_compute.json` gives job accounting. An all-single-thread rerun divided over four dedicated workers is estimated at roughly three hours from measured one-thread CPU work per shard; host contention, I/O and retries can extend it. Offline prefix reuse changes physical token compute; logical query counts cannot be converted directly to latency. `inference/resource_ledger.py` summarizes the original resource-job measurements (including stopped or duplicate attempts) separately from native process telemetry. These are overlapping accounting scopes, not additive totals.

## Artifact layout and code map

All proportions in summary CSVs are fractions (multiply by 100 for pp). Look sizes and caps count **fresh rows**; query columns count logical model calls. Null truth and classification are tied to each row's threshold, not simulation nominal gain. `real` and `synthetic` cases each consist of `cell.json` (panel, menu, setting, looks, thresholds) and `cell.npz` (vectors indexed by replay episode, with panel index for simulation). Case arrays give integer counts rather than rounded percentages, all first certificate times (`-1` = none), and log accounts at order `[0, *looks]`. Keys ending `_d0` use τ=0, `_d50` use τ=1/50. `log_search_credit_stakes` contains `log S_l − log K` for each declared stake. `winner_q` and `winner_delta` use descriptive full-panel paired discordance and gain for that selected template, not its episode oracle. `real_permutations.npz` stores the actual sampled prefixes in matrix row coordinates; simulation prefixes replay from the declared panel-index seed streams. Simulation `*_panels.npz` files store the predetermined correctness matrices, in the order of the four `fixed_panel_seeds`. Bulk inputs/results are Git LFS objects.

| Artifact under `results/` | Meaning and implementation |
|---|---|
| `pilot/` | Label-free logits for the initial rejected multi-sequence check and the accepted reference and cross-thread checks. `inference/collect.py:compare_score_outputs` computes the pair counts, argmax disagreements and logit differences. The collected accepted pilot process counters are in `frozen/pilot_checks.json`. |
| `inference/matrix.npz`, `inference/inference.parquet`, `inference/inference.json` | `inference/collect.py:collect`: authoritative ordered ID-by-prompt predictions, keys, correctness, category, option counts, token/logit output, and compute/attempt telemetry. Unavailable option logits are missing, not zero. |
| `real/`, `synthetic/` | `replay/run.py:choices`, `episode_outputs`: common sampled prefixes, ERM default-first / smaller-ID tie order, exact total-minus-search oracle on the entire complement. `make_sim_panel` fixes integer flip counts and uses shared/private rank scores; reports empirical dependence in case JSON. `replay/audit.py:decisions` computes threshold tests. |
| `summary/reuse.csv`, `anchor_gains.csv`, `reuse_contrasts.csv` | `replay/summarize.py:reuse_report`, `nested_and_reuse_contrasts`: signed search-minus-oracle and absolute errors, MAE, quantiles, exact real anchor gain counts, and matched n/K differences. `path=-1` for real is an equal average over the fixed paths, keeping all within the same resampled permutation and deduplicating full K. |
| `summary/reports.csv` | `reuse_report` compares locked-winner fixed audit mean and same-search mean against one exact oracle, signed and MAE. `replay/audit.py:exact_accuracy_interval` inverts both hypergeometric tails on the integer complement correct count (fixed t). Width in score units. Absolute-only score costs one call per row; score+paired report costs two except when winner equals default. |
| `summary/naive_reversals.csv`, `nested.csv` | `adoption` uses search and complement counts with strict `exceeds`; `nested_and_reuse_contrasts` checks paired menus on precisely the same permutation and complement. `path=-1` uses all four fixed paths but the repeated unit remains a permutation. |
| `summary/decisions.csv`, `synthetic_panel_decisions.csv` | `cert_stats` counts actual alternatives and nulls, certified truth, abstentions and capped audit cost at each common look (standalone exact reported at full planned cap). `false_joint` divides by all; `false_cond_null` divides by oracle nulls; `false_share` divides by certificates. `true_joint` divides by all; `power` divides by oracle alternatives. Missing = undefined ratio. |
| `summary/decision_contrasts.csv` | `contrasts`: hybrid minus named comparator costs and decisions on matched permutations at the common cap, 2,000 percentile bootstrap resamples with per-panel strata and fixed real menus in each bundle. Descriptive intervals, not multiplicity-adjusted efficiency gates. |
| `summary/efficiency.csv`, `efficiency_strata.csv` | `replay/efficiency.py:efficiency_gate`: six anchor comparisons at τ=0 only, 20,000 matched bootstrap resamples for the one-sided cost bound; one-sided conditional binomial bounds for directional decision differences and comparator power, with per-stratum counts and weights. Each endpoint spends .05/18. |
| `summary/mechanism.csv`, `synthetic_panels.csv` | `adoption` measures `log(C_t) = log(pooled evidence) − log(audit-only evidence)` at search lock and cap. Summaries exclude and separately count known-default and deterministic-support-positive paths at that look. They are path evaluations, not conditioned on absence of an earlier statistical certificate. Max-stake credit paying the penalty and `C_t>1` are distinct. Panel diagnostics report realized flip rates, gains and correlations. |

Decision tests in `replay/audit.py`:

- `student_bound` uses the complement prediction SE and a one-sided t critical value; it ignores selection, with a fixed lowest-nondefault-identifier control reported separately.
- `betting` uses a finite-population remaining-mean correction starting before search, mapped from the complement threshold into the full panel. It updates log products on the realized paired difference `D=Y_J−Y_0` using the equivalent `X=(1+D)/2` factors. Both audit accounts incorporate observed search outcomes in the correction. `audit`, `hybrid` (ρ=1/2), `pooled` (ρ=1) examine identical scheduled looks and use shared stakes/multiplicity discount where applicable. `search_only` is discounted pooled evidence at lock.
- `exact_critical` computes the first observed win count whose worst conditional hypergeometric tail over **all** feasible null population discordance counts clears the threshold. Cached critical values do not approximate tails. `exact_group` uses equal spending across positive looks; `exact_fixed` uses .05 once at cap.
- `support` certifies only if every unobserved completion exceeds the margin, with integer comparisons to avoid equating threshold ties with wins. `first_time` emits first passage. `costs` charges cap to unresolved replies, no paired audit to `J=0`, and a fixed-only design the full scheduled cap; this is distinct from fresh absolute scoring. Add `nK` for logical total calls. No physical call is made a second time during replay.

Uncertainty conditions on the fixed panel(s) and menus, not an ensemble of new tasks. Each actual comparison is paired by episode; synthetic panel strata are kept fixed. Mean summaries use design-stratified Monte Carlo SEs for descriptive 95% limits (`linear_normal`); paired differences use the bundled percentile bootstrap (`Bootstrap`). Binomial marginal intervals use Clopper–Pearson, with conservative simultaneous aggregation across fixed strata/paths and ratio bounds where applicable (`proportion`). Separate one-sided efficiency bounds govern the declared, multiplicity-controlled gate; they do not adjust the policy-level false-certification theorem across settings.
