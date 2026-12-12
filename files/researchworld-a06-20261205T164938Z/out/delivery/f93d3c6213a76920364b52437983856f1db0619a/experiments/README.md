# Reproduce the prompt-search and audit experiment

This directory owns inference, design-based reporting, statistical reductions and their data. All fractions in result CSVs are in proportion units (multiply by 100 for percentage points); an empty CSV cell is undefined or not applicable, not zero. `PROTOCOL.md` is the pre-outcome design and `locked/` contains the fixed test cohort. Main labels were not used to design prompts, choose the model, select a compute tier or change the analysis. No withheld study material was sought or encountered in this analysis. We do not ship benchmark question text or model weights.

## Environment and public assets

- Linux x86-64; Python 3.11.2; dependencies fixed in `requirements.txt`. Actual inference on Intel Xeon Gold 6230 CPU, no GPU/API, one inference thread shifting across workers, and the official `llama-cpp-python` 0.3.38 manylinux2014 x86_64 CPU wheel (wheel SHA-256 `9a27213ff2b65614f3a25d87cf1721829588ed475650e84ded16a8dedb033426`; see [upstream release](https://github.com/abetlen/llama-cpp-python/releases/tag/v0.3.38), upstream MIT). Hold hardware and backend constant for choice-level replication. Record time/parallelism separately from result values.
- [MMLU-Pro public dataset](https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/tree/b189ec765aa7ed75c8acfea42df31fdae71f97be), fixed revision `b189ec765aa7ed75c8acfea42df31fdae71f97be`, model card's asset declaration MIT. Main uses only the test parquet and locked simple random cohort, not the validation outputs. The source contains 12,032 test and 70 validation questions; validation is infrastructure only. Read hashes and resolved file names in `fetch.py`.
- [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9), model release revision `91cad51170dc346986eccefdc2dd33a9da36ead9`, upstream Apache-2.0 per pinned `LICENSE`. Use the released `qwen2.5-1.5b-instruct-q4_k_m.gguf` file verbatim. No model training. These license statements describe upstream assets, not a license for this study.

```sh
python3 -m pip install --only-binary=:all: -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m unittest -v test_design
python3 fetch.py assets
```

Keep TLS verification on. Fetch writes atomic verified assets; required disk for the model is about 1.1 GB. Compare the actual `installed wheel` to the hash above when reproducing inference. Git LFS is needed for bundled bulk results (`git lfs pull` from the delivery clone). All code commands below run from this directory.

## Full CPU inference

Verify/recreate cohort selection, using only IDs in the pinned test. The regeneration writes a new path to avoid overwriting the locked file.

```sh
mkdir -p run/shards run/logs
python3 panel.py freeze --test assets/test.parquet --out run/cohort.json \
  --size 2048 --seed 398361720 > run/cohort_meta.json
cmp locked/cohort.json run/cohort.json
```

Run the loop concurrently with one worker per physical/logical allocated CPU (set `-P` to how many isolated single-thread CPU workers you can afford; here 24 is an example, not a requirement). This command does not redownload weights. If stopped, inspect job completion and rerun only missing shards under the same config, keeping any failed paths separate.

```sh
seq 0 47 | xargs -P 24 -I @ bash -c '
  i=$1; printf -v n %02d "$i";
  python3 -u inference.py --data assets/test.parquet \
    --model assets/qwen2.5-1.5b-instruct-q4_k_m.gguf --cohort locked/cohort.json \
    --threads 1 --shard "$i" --shards 48 --out "run/shards/shard-$n.parquet" \
    > "run/logs/shard-$n.log" 2>&1
' _ @
python3 panel.py combine --test assets/test.parquet --cohort locked/cohort.json \
  --shard-dir run/shards --shards 48 --out run/real_panel.parquet
```

Choice decoding: Qwen ChatML with fixed system role and assistant prefix `Answer:`. For each rendered question and given choices, verify contextual tokenizer maps each allowed space-prefixed letter to one distinct token with no retokenization of the preceding prompt. Choose its largest logit at the last input position (first letter on exact ties); no rationale, answer extraction or retry. Reuse a common within-format prefix **computed from tokenized prompt texts**, not from correct options or prior outputs. Each challenger has a separate suffix and scored choice. `score_group` discards KV cache after the fixed branch point before each suffix. A standalone call can recreate that boundary from texts and evaluate just one prefix/suffix. **Use the same segmentation even for standalone calls.** Unsegmented single-batch prefill produced different choices on 3/66 disjoint validation comparisons despite identical prompt hashes; the segmentation/backend are part of the decoder. Repeating the *same* segmentation without prefix sharing matched all 66 checked choices in a separate validation check (`--verify --seed 190374 --N 2`). Do not label this rule as official chain-of-thought accuracy or promise floating-point invariance. Rows with invalid tokenization/context/data cause an explicit failure, not an incorrect or missing score silently filled in.

Inference resource bookkeeping: `real_panel.json` records per-shard measured app elapsed, worker process CPU time and max RSS, logical tokens that would be submitted as separate contexts, physical prefix-shared prefill tokens, one selected answer per call, zero additional autoregressive decoding steps, and retained file size. The panel's 67,584 model choices are research evidence, not an extra deployment audit. In the observed shared-host dispatch, inference used 67.44 process CPU hours; the span from first submission to the last shard metadata write was 4 h 13 min including queueing. Slowest worker elapsed was about 2 h 57 min, with maximum worker RSS across shards 2,164,264 KiB (3,000 MB reserved per worker). More concurrent workers can make CPU and elapsed totals diverge; per-shard time sums are not wall time. The disjoint prefix-sharing validation path measured about 206 s for 2 items × 33 prompts (not a high-precision throughput estimate). `diagnostics/attempts.md` records validation checks, failed attempts and the summary-only correction.

### Reproduce the Appendix F decoder checks

These validation-only runs use the pinned `assets/validation.parquet` from `fetch.py`, not the test split or locked test cohort. The commands use one thread, one shard, and all 32 challengers plus the incumbent. The first two runs use the same two validation questions (IDs 34 and 37); the standalone check uses a different two (IDs 2 and 52). Run into a new directory to preserve the bundled probes.

```sh
mkdir -p run
probe=$(mktemp -d run/validation.XXXXXX)
model=assets/qwen2.5-1.5b-instruct-q4_k_m.gguf
python3 inference.py --data assets/validation.parquet --model "$model" \
  --N 2 --seed 59210 --threads 1 --shard 0 --shards 1 --candidates 32 \
  --independent --out "$probe/pilot1-thread.parquet"
python3 inference.py --data assets/validation.parquet --model "$model" \
  --N 2 --seed 59210 --threads 1 --shard 0 --shards 1 --candidates 32 \
  --out "$probe/pilot-prefix.parquet"
python3 inference.py --data assets/validation.parquet --model "$model" \
  --N 2 --seed 190374 --threads 1 --shard 0 --shards 1 --candidates 32 \
  --verify --out "$probe/pilot-verify.parquet"
```

Compare the unsegmented and segmented runs by item, prompt ID and rendered-prompt hash. The reference comparison has 66 identical prompt hashes and 3 differing choices. The separate `--verify` run repeats the **same** segmentation per standalone call and raises on any disagreement; the completed metadata must show 66 checks. To perform both checks on the bundled probes without new inference, use `probe=diagnostics` instead.

```sh
python3 compare_validation.py "$probe/pilot1-thread.parquet" "$probe/pilot-prefix.parquet"
python3 - "$probe/pilot-verify.json" <<'PY'
import json
import sys
from pathlib import Path

meta = json.loads(Path(sys.argv[1]).read_text())
assert meta["standalone_predictions_checked"] == meta["calls"] == 66, meta
print("standalone_predictions_checked=66")
PY
```

## Analysis (no model needed if using the retained panel)

`run/real_panel.parquet` can be replaced in the first command by the delivered `results/real_panel.parquet`. `replay.py` derives deterministic PCG64 seeds from constant `SEED` and explicit stream, panel, trial and (where applicable) n/K keys. Each real row is identifiable by `(scenario,panel_id,trial_id,n,K)`; the full subset and candidate order follow from `trial_draw`. Candidate column 0 is the incumbent; columns 1–32 follow `inference.CANDIDATES`. Audit RNG permutes the *sorted* complement of T, uses the cached incumbent only to form strata, and retrieves sample-only challenger outcomes. Splits and audit outcomes can be regenerated, and sufficient counts/decisions can be checked without re-running the LLM. `test_design.py` exhaustively verifies small HG inversions and power, threshold equality, missing cells, degenerate supports, and complete paired joins.

Run independent compute stages (they may be submitted as separate single-CPU jobs). The factorial and controlled sharding below reproduces the observed dispatch; independent panel IDs or scenario IDs cannot overlap.

```sh
python3 replay.py real --panel run/real_panel.parquet --out run/real
python3 power.py --M 1920 --grid 40 --out run/power_m1920.csv
python3 replay.py factorial --panels 256 --panel-offset 0 --out run/factorial-0
python3 replay.py factorial --panels 256 --panel-offset 256 --out run/factorial-1
python3 replay.py controlled --scenario-start 0 --scenario-stop 16 --out run/controlled-0
python3 replay.py controlled --scenario-start 16 --scenario-stop 32 --out run/controlled-1
python3 merge_segments.py factorial --out run/factorial run/factorial-0 run/factorial-1
python3 merge_segments.py controlled --out run/controlled run/controlled-0 run/controlled-1
python3 summarize.py --real-dir run/real --synthetic-dir run/factorial \
  --control-dir run/controlled --exact-power run/power_m1920.csv --out run/summary
```

Stage JSON files record timings. `python3 record_runtime.py results` assembles the measured stage CPU/elapsed and memory ledger. In the original runs only, `--submit-logs`, repeatable `--completed-resource-status` snapshots, and `--original-work-dir` can add dispatch records; `--assets` records disk sizes of the verified inputs. Status snapshots retain only a recent subset of closures. First submission through the last original completion-file write is an observed dispatch-to-output span including queueing and overlapping workers, not the sum of app CPU seconds or an exact scheduler completion time. Panel assembly accounts for *all* prespecified shard rows, rejects missing/duplicate rows, verifies release answer keys and all rendered prompt hashes, checks lengths and tokenizer/backend consistency, and hashes the retained outputs. The same integrity check can run without assembling the panel (`panel.py check-shard` with the same input arguments, substituting `--shard` for `--out`). The delivery's `results/` layout flattens stage directories. To verify the locked design and cross-link the real panel, decisions and audits after downloading the bundle, run `python3 verify_results.py results` (case-count and hash manifest at `results/manifest.json`). For a fast reanalysis from the complete retained cases, regenerate the tabular summaries without fetching the model or benchmark:

```sh
python3 summarize.py --real-dir results --synthetic-dir results --control-dir results \
  --exact-power results/power_m1920.csv --out run/reanalysis
for f in run/reanalysis/*.csv; do cmp "$f" "results/summary/${f##*/}" || exit 1; done
```

The pinned environment reproduced all 16 summary CSVs byte for byte from the integrated delivery checkout. Runtime JSON is not expected to match.

### Observed reproduction costs

Use the final measured `results/runtime_ledger.json` to plan reproduction on comparable hardware. After inference, the retained-panel replay took about 4.9 minutes app elapsed (single CPU, maximum RSS 247,608 KiB); the combined summary about 23 s (maximum RSS 1,395,400 KiB). The two 256-panel factorial producers took 98.7 process CPU seconds total; the two 16-scenario controlled producers took 5,168.5 process CPU seconds total. The exact-power computation originally took about 49 s wall time; no separate CPU measurement was retained for it. The six successful main stages total 68.99 measured process CPU hours, or 69.47 including measured validation and earlier summary attempts. Neither total includes exact-power CPU time, asset download, synthetic file merges, verification and unmeasured failed invocations. Timings reflect the actual CPU host/load; they are not a guarantee for another host. The full LFS-backed result payload is about 143 MB unpacked, plus about 1.12 GB of verified public inference inputs downloaded separately. The complete required bundle is not reduced for the optional 100 MB venue-upload constraint.

For the manuscript display regeneration commands and figure/table-to-script map, use `../figures/README.md` in the integrated release, after generating or fetching these summaries. No submission-style archive is assumed by this entrypoint.

## Data and source map

| Files (under `results/`) | Producer | Semantics |
|---|---|---|
| `real_panel.parquet`, `real_panel.json` | `inference.score_group`, `panel.combine` | Every retained original inference `(item_id,prompt_id)`, prompt hash, enabled option count, generated choice vs release key, resource/pin ledger. |
| `real_search.parquet`, `real_panel_diagnostics.csv` | `replay.search_block`, `replay.real` | Complete search trials including untouched reference, real-permuted counterfactual, exact clone. Sufficient score numerators `W_T,W_V,B_T,B_V`, cohort `N`, gap, switch and leverage totals, reference-only within-library best. `swap_twice_sum/(2*swap_n)` is the mean half leverage for a trial, not a confidence interval for a single selected candidate. |
| `real_audit.parquet` | `replay.observe_audits`, `replay.audit_frame`, `audit.fresh_reports` | One row per `(trial_id,m)`, locked n=128,K=32. `B,W` are exact V incumbent and winner success counts. Record actual SRS and allocated stratum counts and reports. Scores are proportions, `*_lo_count`/`*_hi_count` normally divide by `M` for score endpoints; subtract `B` first for gain. Reuse score endpoints are already proportions; projected has only bounds. Nonfinite point values are missing. |
| `synthetic_search.parquet`, `synthetic_panel_diagnostics.csv` | `replay.generated`, `replay.factorial` | Factorial panels distinct from the LLM; same seeded innovations allow paired factor contrasts at the independent panel unit. `scenario` encodes latent correlation and standout mean. |
| `controlled_audit.parquet`, `power_m1920.csv` | `replay.fixed_audits`, `power.power` / `power.scan` | Per `(scenario_id,trial_id,m)` controlled fixed-count empirical audits; separate exact computed promotion probabilities for hypothetical finite pools, not observations of the real LLM. Record both design margin and attainable finite-pool margin. |
| `summary/real_search_levels.csv`, `real_search_contrasts.csv`, `real_search_transfer.csv`, `real_point_decisions.csv` | `summarize.level_summary`, `search_contrasts`, `points` | Absolute and paired delta metrics, search lift transfer rates and integer-threshold deployment point confusion. Includes unchanged winners. `units_n` for conditional rates is their eligible denominator. `count` is the numerator when applicable. |
| `summary/audit_fidelity.csv`, `audit_decisions.csv`, `audit_paired_vs_direct.csv`, `audit_paired_allocation_ablation.csv`, `controlled_exact_power_check.csv` | `summarize.evaluate_audit`, `audit_summary`, `exact_power_check` | Report validity, precision, policy decisions by class/margin, and paired differences (other method minus direct SRS, plus allocation minus each incumbent-informed SRS control in `audit_paired_allocation_ablation.csv`). `m=0` has no new winner calls; exact/Monte Carlo comparison is only for simulated direct/allocated promotion. Coverage, width and signed error are shared by score and gain under the same exact incumbent translation. |
| `summary/audit_paired_vs_zero_calls.csv`, `summary/real_audit_margin_pairs.csv` | `summarize.evaluate_audit` | Pair on the same real trial and locked winner: each fresh report minus `reuse` or fixed-library `projected`, with `baseline_m=0`. Cross-budget translation shares the exact incumbent cache, but the comparisons are **not** matched new calls. Projection has no point estimate, so bias/RMSE differences against it are undefined. Margin pairs give policy contrasts on exact realized gain-minus-threshold bins; `units_n` is the number of paired trials in that bin, not the number of audits summed across budgets. |
| `summary/*mechanism_contrasts.csv`, `synthetic_search_levels.csv` | `summarize.real_sensitivities`, `factorial_contrasts`, `level_summary` | Paired clone/permutation/factor changes; distinguish finite real panel from independent synthetic panel uncertainty. |
| `summary/real_audit_allocations.csv`, `real_call_cost.csv` | `summarize.audit_summary` | Actual counts allocated within replays and prospective costs for a single locked winner and budget. Cached fresh costs only m new winner queries; b cache not free if absent; cold paired needs up to 2m sample calls. |

MC intervals in summaries are **not audit report intervals**; they quantify numerical uncertainty over replay draws under the observed panel, conditional fixed counts, or independently generated panels, as indicated. A paired difference uses matched samples and confidence limits for its mean, not overlap of marginal error bars. For paired decision differences with fewer than five A-only or B-only events, the code instead subtracts opposing endpoints of two 97.5% exact binomial intervals for the discordant event rates. The resulting conservative interval does not shrink to zero merely because no discordance was observed. `discordant_plus` and `discordant_minus` are the eligible discordant counts, and `mc_interval` identifies the guard. Empty truth classes and nonexistent conditional denominators remain undefined. False promotion in the **point** analysis compares equal strict thresholds to exact truth; certification is the separate 95% interval policy. Neither treats repeated tuning on the audit as valid. Costs count `(item,prompt)` pairs, not interchangeable token/latency units.
