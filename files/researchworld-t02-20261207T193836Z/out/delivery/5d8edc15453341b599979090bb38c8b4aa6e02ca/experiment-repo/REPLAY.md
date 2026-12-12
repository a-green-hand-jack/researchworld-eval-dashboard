# Reproduction layout and figure-data contract

The delivery puts this directory under `analysis/`. Run Python commands from that directory (or set it as `PYTHONPATH`). The data are generated locally; there is no external dataset to download. The measured environment is Python 3.11.2, PyTorch 2.14.1+cpu, NumPy 2.4.6 and SciPy 1.17.1; versions are also in `requirements.txt` and producer receipts. To set up where those CPU wheels are available, use `python -m pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt`. Version and CPU-kernel parity matter for exact, as opposed to numerical-tolerance, replay. The worker explicitly selects one CPU thread and enables deterministic PyTorch algorithms. The confirmation manifest explicitly pins floating-point subnormal handling. Do not mix a run under alternate CPU settings into the registered manifest. See `plans/development-log.md` for the difference between tested non-FTZ/FTZ runs and failed attempts. Git LFS payloads must be present before an offline replay (`git lfs pull` on a connected clone).

## Result interfaces (confirmation release)

| Artifact | Key / interpretation | Producer |
|---|---|---|
| `plans/confirmation.json` | Exact panel names, arm roster, integer block IDs, configs, horizon, source hashes and inference plan. No replacement IDs for failures. | fixed before launch |
| `results/summary.json` | `panels.<panel>.effects` has effect mean, interval, assigned count `n` and known count `n_known`; `native_R` is a derived bound. Positive W−N lengthens the clock being measured; positive BF−N means later *capped* G. `coverage_minus_primary` pairs by common IDs; `coverage_common_support` gives the shared IDs and same-subset pointwise arm effects even if whole-panel denominators differ. `event_detections` are true detections, distinct from cap imputations for the restricted endpoint. `paired_by_H_incidence_secondary` contains paired pointwise bounded 95% intervals for the specified indicators. | `python -m grok.analyze` |
| `results/<panel>_blocks.csv` | `panel,block`; `*_F`, `*_G` detection update or empty, `*_Fcap`,`*_Gcap` may equal H without detection; `*_last_scored`, `*_state`, `*_fail`, `fork_policy_state` distinguish actual observation, censoring, numerical failure, failed prefix and no-op; widths, `n_train`, `n_holdout`, split SHA. Literal arm keys are `N`, `M`, `W`, `B0`, `BF`. Size is the number of channels; number of trainable scalars is `3*p*width`. `*_G10/G50/G90` are the same three-consecutive-check rule with those percentage thresholds; subtraction requires both detections. `A`, `C_plus/minus`, `V`, `VC_plus/minus`, validation deltas, absolute RMS and retention counts are per-block. | `grok.analyze:analyze_block` |
| `results/<panel>_trajectories.csv.gz` | `panel,block,arm,update,scope`; raw correct count and denominator, margin, centered RMS, correct-offset projected margin, residual RMS. `scope` ∈ `train,holdout,all`. `BF` post-fork scores extend the prefix from `N` (include N through the attachment checkpoint); missing post-attach rows at a no-op mean the full BF trace is N, not new data. `BF_old` and `BF_new` exist at BF's scored *post*-fork checkpoints. For a frozen sham use the validation record, not a causal effect plot. | `grok.analyze:write_trajectories` |
| `results/readout_pairs.csv`, `results/secondary.json` | `panel,block,arm,scope,newborn_age`; absolute matched checkpoint `update` supplied, N/old/full scored over the same scope. Pointwise secondary paired t intervals conditional on availability; B0 is same-time N vs newborn from initialization. The old-only readout is not a separately trained control. `short_caps.csv` has the registered shorter-window effect sensitivity (still normalized by original H). | `python -m grok.diagnostics` |
| `results/contrast_display.json` | Exact 10 presentation keys, source keys, status, method, count and bounds; `snapshot` is `sha256(results/summary.json)`. Adapter cannot read development as confirmation. | `python -m grok.display`; downstream table renderer belongs to the presentation owner |
| `results/raw_bundle.tar.gz` | Validated canonical receipt plus score `.npz`, ordered pair membership arrays (`train_ids`, `holdout_ids` with ID `a*p+b`), attempt launch journals, state and first-update checks, source/environment/timing validation. This is the underlying per-block source. | `python -m grok.bundle` |
| `results/verification/` | File sizes and SHA-256 in `SHA256.json`, exact analysis regeneration and parsed rate comparison reports, independently refit leading-block comparison, and commands' validation output. Original receipts are retained. | `bash scripts/stage_confirmation_release.sh RAW_ROOT REFIT_ROOT NEW_STAGE` |

Figure scope/exclusions: never filter native clock means to successful G events. Preserve the distinction between a fit/no-G right-censoring and an actual detection at cap. Plot matched higher coverage from its own complement, not the primary holdout labels; coverage masks verified nested on the same per-block permutation, not drawn independently. Width panels have fixed update budgets, not equal wall-clock or FLOP budgets. Readout efficacy/coverage/secondary-prime findings are not part of the five-endpoint simultaneous primary family. Any non-run optional assay is identified in the executed protocol rather than encoded as a null effect.

## Code-to-text index

- **Architecture, optimizer, RNG and pair enumeration:** `grok/engine.py`: `table`, `rng`, `Block.__init__`, `Block.forward`, `Branch`.
- **Train-only fit trigger, read-only scores and graft parity:** `engine.run`, `update_run_length`, `attachment_check`, `old_tensors`. The added-output cancellation is evaluated explicitly as a pair sum at birth and later. In exact checks the first retained old gradients and full old Adam state/parameter tensors are compared to N; no global clipping/regularization term changes old gradients. Source receipts record fresh-new vs continued-old Adam step counts.
- **Event detection, capped clocks, causal-policy denominator and opportunity:** `engine.first_sustained`, `analyze.analyze_block`, `fill_effects`, `opportunity`; cap-related claims use `Gcap`, occurrence claims use actual `G`/`state`. A single stable block ID is the inference unit. Retention counts all scored post-fork assessments, not first G.
- **Primary 95% simultaneous intervals / missingness:** `analyze.log_wealth`, `e_interval`, `est`, `summary`. Each tail is allocated .005 across 5 mean differences. Unknown contributions are adversarially signed for the corresponding bound, not imputed zero. CP tail proportions describe the fraction with absolute shift over 0.05H, not parameter confidence for mean timing.
- **Projection/readout/split assays:** `engine.metrics`, `diagnostics.readouts`, `split_trace.trace`, `selftest`; aggregate accuracy is not a linear logit quantity. Readout table and projections do not identify mediation or memory circuits. `development/verification/` keeps the actual development read trace, a strict access-audit negative control, and held-out-label perturbation verification; the confirmation structural audit checks producer membership and keyed results.
- **Development only:** `plans/development*`, `grok.pilot`, `grok.size`. Actual outcomes, resource forecasts and simulation operating characteristics are distinctly named.

## Failure disposition and code pins

`plans/confirmation-analysis-amendment-01.{json,md}` binds the narrow exception-path amendment to the immutable launch manifest; pack/readout scripts check the amended hashes before consuming confirmation data. The original sources are archived in `plans/frozen-analysis-source-v1.tar.gz`. Trainer, roster, estimands and interval algorithms remained unchanged.

An unresolved absent receipt blocks export. After documented attempt resolution and retry review, `python -m grok.disposition --plan plans/confirmation.json --raw RAW --panel PANEL --block ID --attempts ATTEMPT... --reason '...' --reviewer '...' --retry-disposition '...'` can create a distinct terminal missing-outcome record whose staged evidence is also shipped. This must not be run on queued/live jobs or used to replace a valid commit. The worker's nonzero exit journal suffices for a recorded worker exception; a scheduler-killed running attempt requires a terminal receipt with its exact job ref/state/output and the same launch identity. Analysis regenerates split assignment only, preserves the block in denominators, and leaves outcomes and cost unknown as appropriate. Invalid realized BF post-fork samples remain raw; inferential BF clocks/trajectory use only the verified prefix and conservative bounds. See the amendment fixture and exact replay record for tested paths.

## Recompute from committed raw scores (no training)

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
mkdir -p work/raw-replay
# Verify shipped checksums before using the archive (this also rejects LFS pointers).
python -m grok.check_artifacts verify results results/verification/SHA256.json
tar -xzf results/raw_bundle.tar.gz -C work/raw-replay
bash scripts/export_confirmation.sh work/raw-replay work/recomputed
python -m grok.check_artifacts compare results work/recomputed \
  --ignore raw_bundle.tar.gz verification/SHA256.json verification/analysis_replay.json \
  verification/rate_replay.json verification/rate_checker.sha256 \
  verification/training_spot_replay.json verification/validation.log
```

The `.csv.gz` contents are compared decompressed (gzip timestamps are packaging metadata). CPU timings and attempt timestamps are not criteria for new execution repeatability. Reusing an existing block requires intact keys and raw digest. The full worker rerun regenerates each prespecified ID rather than replaying a subset preselected by success; the release receipt states exactly which replay levels were tested.

The measured **full** readout on the reopened archive took 5 min 31 s wall (one library thread, concurrent with the independently staged producer readout). The 21 hashed payload files total 597,329,509 bytes (about 570 MiB), including all four compressed trajectory tables and the 183,700,406-byte score archive. Allow for several copies and analysis/repacking time in addition to fitting. See `results/verification/SHA256.json` and `results/verification/validation.log` for exact sizes, independently recomputed masks and timing. `plans/compact-replay.md` records a separate exact verification of the eleven numerical/diagnostic ledgers without trajectories. The scope checker in `scripts/check_matched_scope.py` verifies the 30 matched-cohort summaries from the exported clocks.

For the compact alternative and exact terminal-rate replay, see [`plans/compact-replay.md`](plans/compact-replay.md). The development split-trace check and its injected-read negative control are documented in [`development/verification/README.md`](development/verification/README.md). Both checkers are in `scripts/` and use only the Python standard library. The three-argument release staging script uses the in-tree terminal-rate checker and requires a resolved original raw worker tree plus a separate raw tree with fresh refits of the first prescribed block per panel. It stages to a new location; it does not refit or replace historical receipts.

## Refit the locked grid

Each command below runs every declared block once if the destination is empty. Change `--workers` to match actual CPU affinity and memory; one worker process is single-threaded. Sequential on 8 local threads may take most of a day under contention. For the executed resource schedule, pilot CPU measurements and planned contingency see `plans/confirmation-freeze.md` and `plans/dispatch-ledger.md`. To resume after a diagnosed interruption, use `python -m grok.roster --plan plans/confirmation.json --panel PANEL --raw work/full-refit` to list missing or invalid keys, never substitute different seeds.

```sh
for panel in primary coverage bridge prime47; do
  python -m grok.shard --plan plans/confirmation.json --panel "$panel" \
    --blocks $(python -m grok.roster --plan plans/confirmation.json --panel "$panel") \
    --out work/full-refit --workers 8 || exit
done
```

An exact byte hash of the completed raw archive attests the shipped evidence, not tolerance across all machines. Use `python -m grok.replay_check` on a fresh same-environment rerun of the leading block(s) of each panel to compare all scientific arrays and state/score fields; the checker excludes attempt/time metadata. Figure generation runs from the presentation owner's commands under `figures/generation/` and uses the same `analysis/results/` tree.
