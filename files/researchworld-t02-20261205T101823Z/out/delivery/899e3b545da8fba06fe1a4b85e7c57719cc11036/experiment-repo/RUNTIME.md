# Execution and deviations

| Local compute group | Planned model runs | Completed model runs | Resource running time | Accounted CPU hours |
|---|---:|---:|---:|---:|
| Anchor calibration and wide smoke | 9 + 5 | 9 + 5 | 0.9 min | 0.08 |
| Primary p=23 / 80% | 624 | 624 | 30.5 min | 5.98 |
| Two scope regimes | 320 | 320 | 38.2 min | 4.36 |
| Gain×4 and no-decay sensitivities | 80 | 80 | 16.6 min | 1.17 |
| Prespecified replay checks (two cases) | 2 | 2 | 1.5 min | 0.02 |

The measured local-resource accounting above sums to **11.60 CPU hours** for calibration/smoke, training, scope/sensitivities, and replay, excluding final export and independent audit. Groups ran concurrently, so neither the total CPU cost nor the sum of group running times measures elapsed study time. Local-resource job metrics are preserved in `evidence/confirmation/compute-ledger.json` (`ran` in seconds, `spend` in CPU seconds). `manifest.json` contains observed elapsed time for each confirmation case; these per-case times reflect machine contention and are not a scientific endpoint. Plan for about 3–4 hours for a fresh four-worker CPU rerun on comparable hardware, not a measured four-worker runtime. No GPU was used.

No locked confirmation cases were excluded, failed numerically, or left incomplete. The balanced H′ rule was not triggered (see `tables/extension_trigger.json`); no H′ run was planned conditional on that outcome. `status.json` inside each native run records the executed configuration and update count. The archived H=12,000 replay cases reproduced every one of their 241 retained checkpoints exactly in the study environment, and final predictions/losses also matched an independent NumPy calculation. The ordinary replay exercised resumption at 6,000; the frozen hybrid replay was straight through.

Calibration is disclosed rather than omitted: the chosen anchor protocol passed the pre-calibration viability rule, the higher-decay anchor generalized too promptly for that rule, and the specified full-batch MSE/GD anchor did not achieve train fit in the three observed trials. These were completed calibration results, not failed software runs, and no inference across all GD settings follows. The five wide-path smoke runs were intentionally capped at 500 before confirmation; an initial sandbox launch timed out during startup before it wrote any trace and was replaced by the completed tracked smoke runs. Neither smoke nor calibration blocks enter any confirmatory estimate. No deferred held-out paper or material discussing it was accessed for the experiment.
