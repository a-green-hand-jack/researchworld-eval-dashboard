# Review 1 of the idea (Brief rev. 2026-11-30 12:00, idea-repo c37df7ce4068)

Verdict: a good, falsifiable frame (H-cap vs. null H-opt, censoring-aware, a scope paragraph). It is not yet decidable as written: P1 is close to tautological, P2 may not separate H-cap from "params / N_train", the capacity probe depends on the optimizer and wd (which are also axes), the sweep is far over budget, and the regime definition depends on t_fit. Items are ordered by how much they change the study.

## Strong
- Two named hypotheses with a null (H-opt) and a commitment to report whichever wins; the objective asks for exactly this.
- Censored runs kept as censored, thresholds fixed before the sweeps, sensitivity check; reference configuration (Nanda) reproduced first; random-label control; no-wd control (Prieto).
- Scope is stated (modular ops, p<=113, <=1e6 params, AdamW).

## Weak / must fix

1. **P1 is nearly true by construction.** If a model cannot fit N_train *random* labels it can still reach 100 % train accuracy on *structured* labels only by learning structure, so train and val rise together. That follows from the definition of t_fit and "generalizes at all", and is not a test of H-cap. Random-label capacity also overstates what "cannot memorize" means for structured labels (compressible). Make P1 testable: state it as a quantitative claim on a *measured* quantity (e.g. fraction of models with rho<1 that show Delta/t_gen > x, against the same fraction for rho>1, with CIs), or drop it as a prediction and keep it as a sanity check. Say what P1 forbids that a "parameters < N_train" account does not.

2. **H-cap may collapse to "parameters / N_train", which is old.** C is measured at fixed optimizer on random labels; if C is roughly proportional to parameter count within and across architectures, P2 cannot tell rho from params/(f p^2), and the contribution reduces to the data-axis picture of Varma 2023, Davies 2023, Zhu 2024 (critical data size), Liu 2022 (phase diagrams of memorization/grokking/comprehension/confusion in data size and wd) and Huang 2024, moved to a size axis. The novel content is only where C(model) and params differ (transformer vs MLP, depth, width at fixed params, embedding vs body). Make that the test: a pre-registered comparison of regime predictors (raw params, width, params/N_train, f alone, rho) with equal flexibility (e.g. one-feature logistic/ordinal regression), scored on held-out architecture and held-out p, not on random folds. State in advance what outcome counts as "rho beats params" (a margin, with a bootstrap CI), and say what is reported if C is simply proportional to params.

3. **C is not a property of the model; it depends on optimizer, wd, step cap and N.** Under wd = 1 the random-label capacity is far below the wd = 0 capacity, and memorization under heavy wd is itself the dynamical variable. So rho conflates the wd axis with the size axis, which makes P2 collapse partly trivial. Also C(N) must be defined: the largest N such that fits within the step budget, over seeds; a single "largest number of random labels" needs a bisection per (arch, width, wd, p) and is a censored estimate too. Specify: probe under the same lr, wd and step cap as the grokking run; the label-set size grid; the criterion (100 % vs 99 %); seeds; how a censored probe is handled; and a cross-check of the probe against the actual memorization stage in grokking runs (memorizing solution before generalizing: train acc 100 %, val near chance).

4. **The regime rule is size-dependent by design.** Grok := Delta >= max(10*t_fit, k). t_fit falls with size for plain optimization reasons, so the ratio criterion flips more easily for large models regardless of H-cap. Report Delta and t_gen/t_fit separately, in lr*wd*t units as well as raw steps, and give the regime as four classes (no fit; fit, never generalizes by the cap; generalizes without delay; delayed), not "grok / no delay". Run the threshold sensitivity across the 99/95/90 % criteria and a few k.

5. **P3 and P4 need concrete controls, not a list.**
   - P3: "monotone in rho" needs a test (Spearman / Jonckheere on seed-level Delta with bootstrap CI, censoring-aware: use survival estimates of t_gen, not means), and the alternatives that also predict a rise (Delta grows because t_fit shrinks as lr is fixed; Davies predicts a non-monotone peak near the interpolation threshold, which P3 forbids and should be checked as a falsifier).
   - P4: define the width parametrizations explicitly (standard vs mu-P-like lr/init, and Omnigrok init rescaling alpha), the wd grid in lr*wd time, and the number of heads / d_head / d_mlp rule so that "width" is not co-varying with head dimension. "The size dependence disappears" must be an equivalence test with a pre-set margin, not a non-significant slope.
   - H-cap and H-opt are not exclusive. State the decision rule for partial outcomes (e.g. share of between-size variance in log t_gen explained by rho after the controls vs by the controls alone).

6. **Budget.** The listed axes (6 widths x 2 depths x 2 archs x 5 f x 4 wd x 3 p x 4 ops x >=5 seeds ~ 29k runs) are over the task's "tens of CPU hours" by orders of magnitude; the sandbox has 4 CPUs. Give a tiered plan with run counts and a measured s/step for the reference model before committing: Tier 1 (p=97 or 113, +): width x f x wd, both archs, 5 seeds; Tier 2: init/lr controls on a width slice; Tier 3: other p, ops, depth, Fourier progress. State which results exist if only Tier 1 finishes. The embedding-MLP is much cheaper and can batch seeds; use it for the dense part and the transformer for the reference slice.

7. **Missing or under-used prior work (check; I read abstracts only).**
   - Gromov, "Grokking modular arithmetic" (2301.02679): grokking in 2-layer MLPs *without* regularization (MSE, plain GD) and an analytic solution; it bears on "no wd" in the scope and on the open item in related_work.md. The no-wd arm should not be assumed to be "no grokking".
   - Liu et al. 2022, "Towards understanding grokking: effective theory..." (NeurIPS 2022): phase diagrams over data size and wd, with a width/depth dependence of the representation-learning regime. Direct predecessor of the "(f, wd) map" in the plan.
   - Lottery ticket and grokking (2310.19470): structure/sparsity vs size.
   - Check Huang 2024 for any width or depth sweep: it is listed as "closest to H-cap" but its size results are not stated in the table.
   - The related-work table says abstracts only; before the paper claims novelty over these, they must be read.

8. **Small clarity points.**
   - Contribution 2 ("memorization capacity ... explains the boundary better than parameter count") and Contribution 1 (a map) need an agreed headline: say which is the main result and which is the fallback if H-cap fails (the map plus the init/lr/wd disentanglement is publishable on its own if done with uncertainty).
   - Define p-dependence: N_train changes with p and f; hold N_train (not f) fixed in one slice.
   - "Generalized = Fourier algorithm" check: say which results need it (small widths may generalize by a non-Fourier solution).
   - Random-label (unstructured op) control: say what is measured (no val accuracy above chance), not just that nobody generalizes.
   - The objective forbids using the already-published paper on this question; the brief and the related-work table do not mention how searches avoid it. A short statement in the reproduction notes of any incidental encounter is required by the task; the idea role should keep searches to specific named works.

## What would make it stronger (not narrower)
- Keep H-cap as the main hypothesis but add a second, cheaper alternative, "effective-rank/norm budget", i.e. wd-limited weight norm at the memorizing solution (Varma's efficiency idea) as a third arm, so the experiments can say which of three accounts the size trend follows.
- Add a double-descent-style fine grid of widths around rho ~ 1 (this is where H-cap and Davies disagree).
- Fix a single "reference config grid" and report all other results as deviations from it.
