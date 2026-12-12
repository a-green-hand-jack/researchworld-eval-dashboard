# Modular-addition width study: experimental record

This repository owns executable analysis and result data for the modular-addition grokking study. `plans/development.json` is a **development-only** roster. No seed in the reserved 2001–2512 namespace can run under that manifest. The study compares native widths and then widens a narrow run at its first sustained fit, keeping old logits, parameters and AdamW state unchanged at the boundary. Read the study's final protocol and results before interpreting a finite-window timing difference as evidence about a mechanism.

## Entry points

Commands below run from the code root with Python 3.11 and CPU PyTorch, NumPy and SciPy. Exact observed versions and runnable replay commands will be recorded with the result export.

```sh
python -m grok.selftest
python -m grok.worker --plan plans/development.json --panel default --blocks 1001 --out work/development
OPENBLAS_NUM_THREADS=1 python -m grok.analyze --plan plans/development.json --raw work/development \
  --out work/pilot-check --panels default --allow-partial-development --trajectories
```

`grok/engine.py`: deterministic pair generation and split, square MLP, train-only fork criterion, fork/B0/sham checks, score tapes. `grok/worker.py`: exact-key planning, phase access guard, attempt journals, atomic validated block commits. `grok/analyze.py`: all-assigned event and capped clock ledger, joint activation/headroom, simultaneous primary intervals (bounded-mean mixture inversion), and paired regime comparisons. `grok/pilot.py`: predeclared first-passing exposure rule for choosing a development regime without inspecting the signs of width contrasts. `grok/selftest.py`: held-out-label perturbation, analytic logit and clock fixtures, inference, state validity, and restart/idempotence checks; these are checks, not empirical data.

## Interfaces for downstream analysis

- `<panel>_blocks.csv`: one row per assigned and validated random block. Name prefix `N_`, `M_`, `W_`, `B0_`, `BF_` gives the arm. `*_F/G` are detections (blank if not observed), `*_Fcap/Gcap` are restricted clock values (cap is not a detection), `*_last_scored`, `*_state`, `*_fail` distinguish administrative censoring, event order, and numerical failures. Split membership is fully reconstructible from block/prime/fraction; raw receipt includes measured split and source fingerprints.
- `<panel>_trajectories.csv.gz` (opt-in): `panel,block,arm,update,scope` key; raw integer correct count, denominator and additive logit diagnostics. BF shares N's entire prefix including the fork checkpoint; BF/BF-old/BF-new rows in this file start at the first assessment strictly *after* the fork. BF-old means the old path after co-training, not a no-graft counterfactual. For no-op BF use the N tape; do not invent measured zero differences as post-fork data.
- `summary.json`: finite-window effect signs are wider minus narrower or active-fit-triggered graft minus narrow continuation; clock effects divide by that panel's H. `coverage_minus_primary` compares two effects on common block IDs, not two significance calls. `effects.*.n` counts independent blocks. At H the event can be detected or right-censored; these states remain distinguishable in the block ledger even if both capped times are H.
- Canonical raw producer receipt: `<raw>/<panel>/<block>/receipt.json` with raw artifact hash, engine+worker digest, versions, split hash, full-table attachment validation, first post-fork AdamW validation and per-arm costs. Shams are validation fixtures, not independent efficacy samples. `costs[arm] = [wall_s,cpu_s]` counts arm training and assessment; the first matched fit-fork step is jointly metered under `fork_audit` rather than charged twice.

Development reports, input locks and confirmation reports use distinct paths. Until the empirical gates pass and the exact confirmation manifest is signed, this is implementation documentation rather than a result.
