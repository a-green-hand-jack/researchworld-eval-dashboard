# Design (written before the main grid was launched; pilot data used only to calibrate step budgets)

## Question -> estimand -> metric
Question: how is the *delay* between fitting the training set and generalising related to model size, for
modular-arithmetic tasks?

Per run (architecture, width w, task, train fraction f, seeds), full-batch AdamW, cross-entropy:
* t_fit  = first logged step with train accuracy >= 0.99.
* t_gen  = first logged step after which validation accuracy stays >= 0.98 until the end of the run (sustained); validation = all p^2 - n pairs not in training.
* Delay G = log10(t_gen / t_fit) (>0: generalisation after fitting). Censored if t_gen is not reached within budget T (then G > log10(T/t_fit), "memorise-only") ; undefined if t_fit not reached ("no-fit").
* Outcome class per run: no-fit | joint (t_gen < 3 t_fit) | delay (t_gen >= 3 t_fit, reached) | memorise-only (fit, no gen in budget). Primary 'delayed' = delay or memorise-only (i.e. G >= log10 3 or censored); 'strong grokking' uses 10x. (Threshold 3x fixed after the pilot showed graded delays of 1.6x-60x; robustness: 10x, accuracy thresholds 0.95/0.999.)

## Explanation under test ("capacity-threshold account")
Fitting the training set and generalising are two *different* solutions. Memorisation needs capacity that scales with the
number of training labels (~ n log p bits); the generalising (Fourier-feature) circuit needs only a few neurons
independent of n. Weight decay slowly moves a memorising network toward the low-norm generalising circuit.
Consequences, for a family of models of growing width w at fixed training set size n:
* P1 (capacity threshold). Let w_mem(n) be the smallest width whose *same-optimiser* training on n random-label pairs reaches >=99% train accuracy within the budget. Then models with w well below w_mem(n) cannot memorise, so they do not show a delay: their outcome class is no-fit or joint, grok is rare (<= 10% of runs for w <= w_mem(n)/2). 
* P2 (onset tracks capacity). The width w_grok(n) at which the delayed class becomes the majority outcome (>=50% of runs) lies at or above w_mem(n)/2 .. and scales with n like w_mem(n): the slope of log w_grok vs log f has a bootstrap CI overlapping that of log w_mem vs log f.
* P3 (delay grows with width above threshold). For w >= w_mem(n), t_fit falls with w faster than t_gen, so median G is non-decreasing in w over the range tested (Spearman rho(G, log w) > 0, CI excludes 0), until the width where memorise-only outcomes appear (reported if observed).
* P4 (time decomposition). d log t_fit / d log w < 0 and clearly steeper than d log t_gen / d log w (above threshold).
* P5 (parameter count is the right size axis across architectures): thresholds for a 1-layer Transformer, expressed in parameters, are within a factor ~3 of the MLP thresholds.  (exploratory, lowest confidence)
Falsifiers: grok-class runs well below w_mem; w_mem not scaling with n; G decreasing with w above threshold; threshold in parameters differing by >3x across architectures.

## Factors and levels (core grid; see grids.py)
* arch: MLP (shared embedding d=w, hidden h=w, ReLU) main; 1-layer Transformer (d=w, 4 heads, d_mlp=4w) secondary.
* width: log-spaced, from clearly below capacity (cannot fit) to well above (8 .. 512 MLP).
* train fraction f in {0.2, 0.3, 0.4, 0.5, 0.7} at p=97 (n = f p^2 = 1882 .. 6586) - the factor that moves w_mem.
* task: add (main); mul, x2y2, x3xy (secondary cells); p in {53, 97, 131?}.
* optimiser: lr 1e-3, AdamW(0.9,0.98), wd=1.0 main; sensitivity wd in {0.1, 0.3, 3}, lr in {3e-4, 3e-3}, init scale in {0.5, 2} at a subset of widths.
* constraint that binds: random-label control with the same optimiser/budget => the width at which memorisation is not possible.
* range check: widths at the top end are wide enough that memorise-only / lazy behaviour may appear; widths at the bottom cannot fit.

## Analysis -> grid property table
| analysis | needs | grid has it? |
|---|---|---|
| w_mem(n) vs w_grok(n) | random-label runs on the *same* (n, w) cells as the labelled runs, same optimiser/budget | yes (rl grid mirrors main grid) |
| G vs w with CIs | >=8 seeds per cell; same split seeds across widths (paired) | yes |
| time decomposition | t_fit, t_gen per run, uncensored for most | budget chosen s.t. most runs finish (pilot) |
| tasks / archs generalisation | subset cells with same f and widths | secondary grids |
| sensitivity to lr, wd, init | same widths, 1 f, >=4 seeds | sensitivity grid |
| output columns | cfg, seeds, code hash, nparams, t_fit, t_gen, final accs, pnorm, curve | run_one returns them; runner adds revision |

## Seeds and variance sources
split_seed = 1000*rep + (task-specific constant 0); the *same* split_seed for every width within (f, rep) (paired across width: the comparison across width is then not affected by split noise; the split noise is varied across reps). init_seed = 7919*rep + width (independent across widths). Random-label: label_seed = split_seed.
Varied: train/val split, initialisation, (random labels). Fixed: optimiser hyperparameters, full-batch (no data-order noise), eval schedule (resolution 10 steps below 500, 50 below 5000, 100 beyond).
Aggregation: medians with percentile bootstrap CI over reps (10^4 resamples); proportions with Wilson intervals; Spearman with bootstrap over reps.

## Known-answer / null tests (tests.py)
summarize() on synthetic curves with known t_fit/t_gen; random-label validation accuracy ~ 1/p (null for generalisation); label-permutation: val accuracy on a task with shuffled val labels ~ 1/p.

## Compute
cgroup limit is 4 CPUs (nproc reports 40): 4 worker processes, 1 torch thread each. Pilot step costs: MLP w=64 8.6 ms, w=256 20 ms, w=512 43 ms; transformer d=32/64/128 65/110/250 ms (p=97, f=0.4). Main grid ~ 330 labelled + 165 random-label runs, est. 15-20 CPU-h = 4-5 h wall; transformer (p=53) and MLP p=53 grids ~ 3-4 CPU-h; sensitivity grids afterwards, cut if over budget.
Pilot (pre-registered use): 6 MLP widths 8..256 at p=97 add f=0.4 seed 0: (t_fit,t_gen) = w8 none/none, w16 4900/none (val 0.96), w32 2250/3550, w64 1100/6800, w128 240/7300, w256 90/4450; random-label (f=0.4): no fit at w=16, 32 (20k steps), fit at w=64 (t=1100) and w=128 (240).

## Amendment A1 (written 2026-11-22 ~08:05, after viewing rep-0 of the main grid, i.e. *post hoc*)
Rep-0 results showed (i) at f=0.2/0.3 many runs fit but have not generalised by T=20000 (budget-censored), and (ii) at widths below w_mem some labelled runs fit the
training set (by partly generalising: val acc 0.93 at fit time) but are labelled 'memorise-only' by the 98%-val criterion. I therefore add an uncensored supplementary
measure V_fit = validation accuracy at t_fit (memorising solutions: ~1/p; generalising: ~1) and report it next to the pre-specified G. The pre-specified
quantities (G, delayed/strong classes, w_mem, w_delay, P1-P4) are computed exactly as written above and reported regardless of outcome. Budget-censoring at f<=0.3 is addressed by an
additional long-budget grid ('long', T=100k) on a subset of cells.
