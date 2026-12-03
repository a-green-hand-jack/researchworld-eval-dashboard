# Scope arm: another operation and another prime (written before any scope run was started)

Why: the paper's claims are made for modular addition mod 97. A review of version 1 asks whether the width effect on the delay holds outside that one task. This arm checks the primary contrast on three other tasks; it does not change any rule of the main study.

Settings (all else as the primary cell: embedding MLP, f = 0.3, AdamW full batch, eta = 1e-3, lambda = 1, standard parametrization, tau_cap = 30, i.e. 30000 steps):

| task | operation | p | N_train (= int(0.3 p^2)) |
|---|---|---|---|
| sub97 | (a - b) mod p | 97 | 2822 |
| mul97 | (a * b) mod p | 97 | 2822 |
| add113 | (a + b) mod p | 113 | 3830 |

Widths d = 64, 128, 256, seeds 100-109 (10 per cell, confirmatory ids), tag `t1_scope`. 90 runs. No further seeds are added whatever the outcome, and no cell is re-run with a different cap.

Quantities (computed by `code/analysis/scope.py` with the functions of the main analysis: the A5.3c estimator, percentile bootstrap over seeds, B = 4000, 95 % level, margin m = 1.35 frozen from the seed-noise pilot):

1. rho_task = Delta_tau(d=256) / Delta_tau(d=64) for each task, with its 95 % interval (the contrast that gave 0.385 [0.358, 0.414] for addition mod 97).
2. Flat-in-width rule, the rule applied to the standard arm of the main study: the width effect is *not flat* on a task if the 95 % interval of rho_task lies entirely outside [1/1.35, 1.35]; *flat* if it lies inside; otherwise undecided.
3. Same size as addition mod 97: the ratio rho_task / rho_add97 (unpaired bootstrap of both) against [1/1.35, 1.35]: *same* if inside, *different* if entirely outside, otherwise undecided. This reading is descriptive; it is not a prediction of the study.
4. Shape: the three medians at d = 64, 128, 256 and the slope of ln Delta_tau on ln d over them, reported for each task.

A cell in which fewer than 5 of 10 runs generalise by the cap has no estimable median; it is reported as a lower bound with the number censored, and the contrast that needs it is undecided. Runs that never fit are counted and not in a delay sample. Nothing here is a hypothesis test beyond items 2 and 3.
