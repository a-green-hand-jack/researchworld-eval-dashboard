# Code, runs and analysis for the grokking-vs-model-size study

Layout
- `grokscale/` engine: `models.py` (batched embedding-MLP and 1-layer pre-LN transformer, exact re-implementations of the reference pilot modules), `train.py` (batched full-batch AdamW with per-run lr/wd/init scale/labels/split/intervention), `run.py` (resumable runner: `python3 -m grokscale.run SPEC.json OUT.jsonl --threads 1`).
- `tests/test_equiv.py` — batched engine == reference `nn.Module`s (forward) and == `torch.optim.AdamW` (100-step trajectory). Run `python3 tests/test_equiv.py`.
- `specs/` — run lists (JSON) and the scripts that generate them. `results/*.jsonl` — one line per run (spec, t_fit, t_gen, norms, full log every 50 steps). `analysis/` — scripts that turn results into tables/figure data.
- Issue #3 is the commitment; `RESULTS.md` (to be written as results arrive) holds verdict-ready numbers; `REPRODUCE.md` has environment, seeds, commands, run times.

## Run-record schema (`results/*.jsonl`)
`id` (unique run string), `spec` (arch, p, d, f, op, task, seed, lr, wd, alpha, cap, stop, event, tag), `status` (`gen` = reached val acc ≥ 0.99 and ran 500 more steps; `cap` = step cap reached), `t_fit` (first step train acc ≥ 0.99, per-step resolution, null if never), `t_gen` (first evaluated step (every 50) with val acc ≥ 0.99, null if never), `norm_fit`, `norm_gen` (total parameter L2 norm at those steps), `n_params`, `log` rows `[step, train_acc, val_acc, train_loss, val_loss, total_norm, group norms…]` every 50 steps (`gnames` names the group columns), `wall` (s), `batch` (runs batched together).
Derived by `analysis/common.py`: Δ = t_gen − t_fit, Δ_τ = ηλΔ, regime class C0–C3, Kaplan–Meier medians with bootstrap over seeds.
Seeds: 0–2 exploratory (reference pilot scan), 10–14 Tier-0 seed-noise pilot, ≥100 confirmatory.
