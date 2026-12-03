# C0 — Nanda-style modular-addition reproduction (FINAL, 5 runs)

`c0_runs.csv`: one row per run. Computed on: p=113, a+b mod p, 1-layer transformer, d_model=128, 4 heads (head_dim 32), d_mlp=512, standard parametrization,
AdamW lr=1e-3, full batch, train fraction 0.30 (n_train=3831), weight decay wd ∈ {1, 0}, step budget 20000, validation = all held-out pairs.
Seeds: wd=1 → 7000, 7001, 7002; wd=0 → 7000, 7001. `t_train99`: first evaluation step with train accuracy ≥ 0.99; `t_val95`: first with held-out accuracy ≥ 0.95
(empty = not reached within the run; the run ended at `ended_step`; wd=1 runs stop shortly after generalizing, wd=0 ran the whole budget).

Result: wd=1 generalizes in 3/3 runs (train 99% at step 140; val 95% at step 4208–5989); wd=0 fits the training set (train acc 1.0) and does not generalize in 2/2 runs within 20000 steps (max held-out accuracy 0.081 and 0.116).
Scope: only this reference (the Nanda-style default) was run. The Power-style decoder and the Gromov MLP references were not run (budget).
Code: `grok/` + manifest `manifests/c0.jsonl`; table by `analysis/c0_table.py`. Raw trajectories: `raw/*.npz`.
