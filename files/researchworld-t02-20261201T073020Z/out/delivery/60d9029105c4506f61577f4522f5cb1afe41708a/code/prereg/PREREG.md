# Pre-registration table — Tier 1 (version 1)

Frozen by the commit that adds this file (hash cited in `experiment-repo`#2 and #4). Later edits are *amendments* listed at the end, never silent. Written from the pilots (`results/pilot1`, `results/pilot2`, 3–4 seeds, p=53) and the measured step times (`results/steptime`); **no Tier-1 run has been seen.** Tier 2 (P5 predictions from measured M, width-stable parametrization, collapse) gets its own frozen table (v2) after the Tier-1 M measurement and before any Tier-2 run.

## 1. Protocol (all Tier-1 runs)
- Task a+b mod p, **p = 53** (p² = 2809 pairs); train set = first n of a seeded permutation; held-out = the rest. n = round(f·p²).
- Model: 1 layer, pre-norm-free attention+MLP as in `grok/core.py`, d_model = d, head_dim 16 (one head of dim d when d<16), d_mlp = 4d, learned token+position embeddings, untied unembedding; read-out at the '=' position. Standard parametrization (the default init of `core.py`).
- Optimizer: full-batch AdamW, **lr 3e-3, wd 1.0**, betas (0.9, 0.98), no schedule. Budget **30 000** steps. Evaluation on the held-out set and the train set every 20 steps up to 400, then every ×1.04 (`eval_steps`).
- Stopping: a run ends at 1.25×t_val99, or `win`=3000 steps after t_val95 if val99 is never reached, or at the budget. **A run's censoring time is the step at which it ended, not the budget** (survival analysis uses it).
- Seeds: 3000–3005 (real labels), 4000–4005 (random labels). Pass 2 (after Pass 1 has been analysed): +4 seeds (3006–3009) in every cell whose Pass-1 P(D) ∈ [0.1, 0.9] or which neighbours (±1 width step or ±1 f step) a cell with P(D) ∈ (0.1,0.9) — rule fixed here, cell list written to `results/main1/pass2_cells.json` before Pass 2 runs.
- Grid: d ∈ {8,11,16,23,32,45,64,91,128,181,256} (≈√2 spacing), f ∈ {0.30,…,0.70 step 0.05, 0.80}; cells not run (declared): d≥128 at f<0.4; d≥181 at f<0.5; d≤11 at f<0.5; d≤8 at f>0.6 (pilot: trivially no-fit or expensive and uninformative). M: d ∈ {8,11,16,23,32,45,64} × n ∈ {300,420,600,840,1200,1700,2400}, random labels in Z_p, same lr/wd/budget/optimizer (stop at train≥0.99).

## 2. Definitions (differences from the Brief are marked **DEV**)
- `t_train99`: first evaluated step with train accuracy (real pairs; all training pairs) ≥ 0.99. `t_val95`, `t_val99`: first evaluated step with held-out accuracy ≥ 0.95 / 0.99. Loss-based (val loss ≤ 0.1·ln p) is reported as a robustness column.
- **DEV (primary generalization threshold = 0.95, 0.99 secondary).** In the lr-3e-3 pilot, 20 of 62 runs that fitted the training set peaked at held-out accuracy in [0.95, 0.99) and never crossed 0.99 inside the budget (30 reached ≥0.99): the 0.99 crossing is inside the plateau noise, not an event. Every regime table/figure is delivered with both thresholds; the Brief's 99 % version is the robustness arm and the per-cell results are in the files for both.
- Regimes (per run, θ=10; robustness θ=3, 30): R1 no train fit by the end; R2 val95 reached with t_val95/t_train99 < θ; R3 val95 reached with ratio ≥ θ; R4 val95 never reached although t_train99 ≤ ended/2 ("stuck", right-censored); *inconclusive* otherwise (train fitted late). Runs with t_train99 ≤ 40 are flagged `at_resolution_limit` and excluded from delay statistics (not from regime counts).
- **Delayed event D** (for the width edge): D = R3 or R4 with t_train99 ≤ ended/θ (a censored delay known to exceed θ·t_train99). D=0: R2. R1 runs are neither (edge fit uses fitted runs only; R1 frequency is reported). Edge diagnostic cells: f with some width with P(val95 within budget) ≥ 0.5 (f ≥ f_min); non-diagnostic f are reported and excluded from P1/P2.
- M(d): logistic fit of P(train99 within budget | random labels) vs ln n, M = n at P=0.5; γ: slope of ln M vs ln d (weighted LS on the per-width M with bootstrap SE); d_mem(n) = M⁻¹(n).
- G(f): for each f, median over generalizing runs at d ≥ 91 of the maximum held-out accuracy.

## 3. Estimators, outcomes and refuting criteria
| ID | Estimator | Supported if | Refuted if |
|---|---|---|---|
| P1 | joint logistic MLE P(D\|d,n)=σ((ln d − a − β ln n)/w) over diagnostic cells; `r = β̂·γ̂` = slope of ln d_edge on ln d_mem; 95 % CI by cluster bootstrap (resample seeds within each cell, and M-runs within each M-cell, 2000 reps) | CI(r) ∋ 1 and half-width ≤ 0.3, and level d_edge/d_mem within [¼, 4] | CI(r) excludes 1; or no edge (w̃ > 1.0 or D-probability flat in d) in diagnostic cells; or R3 in cells with M(d) < n beyond M's CI. CI(r) ∋ 1 but wider than ±0.3 → inconclusive |
| P2 | β̂ (same fit; also per-n edges d_edge(n)=exp(a+β ln n)) | CI(β) > 0; it is compared with 0.5, 1, 1.2 (n log n over this n range) and is reported as separating a given alternative only if its CI excludes it. G(f) at f∈{.3,.5,.7} | CI(β) ≤ 0; or G(f) varies by > 0.02 across f ≥ f_min beyond its bootstrap CI |
| P3 (standard parametrization) | per-cell Kaplan–Meier median of t_train99, t_val95 and delay ratio (censored at `ended`), slope of ln(delay/τ) vs ln d over the top two widths where ≥50 % of runs are uncensored | monotone rise of median delay ratio in d over R3 cells; top-two-doubling slope CI ∋ 0 → plateau consistent; >0 plateau refuted; <0 P3 refuted | flat or falling delay ratio in d within R3 cells |
Power (analysis/run_power.py → results/power/power_v1.csv, inputs from the pilots): with this grid and S = 6 seeds/cell the 95 % half-width of β̂ is ≈0.2–0.45 depending on the transition width; with Pass-2 seeds ≈0.15–0.35. This **separates β = 0.5 from β = 1** (power 0.8–1.0), separates ≥ 3 from all three alternatives, and **cannot separate n from n log n** (slope ≈1.2): the paper says so. The pilot-based exploratory estimate of the edge (not a test) is d_edge ≈ 28, 45, >128 at n = 1124, 1404, 1966.

## 4. Compute (measured effective rates on the saturated host, load 60–105/40 CPUs)
Tier 1 pass 1: 158 batches (89 real-label cells, 49 random-label cells; 6 seeds each) ≈ 30 CPU-hours estimated (analysis/size.py; coarse step model, factor-2 uncertainty), on 8 one-CPU shards. Pass 2 ≈ +8 CPU-h. Tier 2/3 and the C0 reproduction runs are staged after; anything not run is reported "not run (budget)".

## 5. Amendments
(none)
