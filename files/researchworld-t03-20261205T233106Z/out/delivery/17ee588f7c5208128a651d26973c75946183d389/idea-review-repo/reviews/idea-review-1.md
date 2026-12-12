# Review 1 of the idea (Brief, idea-repo wiki rev. 1 at 2026-12-05 23:38 UTC; positioning `d22eac9`)

Reviewed against: the objective (`idea-review-repo`#1 and `/initial-state/inputs/0/*`). The outline of `story-repo` does not exist yet; the plan is reviewed when it does.
Labels: **[M]** measured nothing yet (this is a planning review); numbers below are my *planning estimates*, not results.

## 1. What is strong (keep)
- The three separate senses (reproducibility / accuracy / materiality) and the rule never to merge them. This is the main intellectual asset and answers "which measures and which comparison standards" directly.
- Budget as the controlled variable, with the library default marked: this keeps the deployment constraint the objective asks for.
- Nulls per measure (random ranking; global ranking applied locally) and the retrain-seed noise floor as the natural scale. Few explainer-stability papers have a scale to say "noise is small *relative to what*".
- Hypotheses written before results with direction open, and "negative or mixed is reported". Matches the objective's acceptance of any of three verdicts.
- Scope limits are stated up front (interventional game, tabular classification).

## 2. Weaknesses, ordered by how much they threaten the paper

### W1. The verdict is not yet operational: no pre-declared criterion for "reliable enough"
The objective's answer space is {sufficient, depends, unreliable}. The Brief gives metrics but no rule mapping them to a verdict, and H1/H5 use "most cells", "near-tie tail", "default budgets" without numbers. As written, almost any outcome fits "depends". 
*Strengthen:* fix one primary operational criterion before running, e.g. "top-1 agreement between two independent runs ≥ X and top-k RBO ≥ Y for ≥ Z % of instances at the default budget", with X,Y,Z set *relative to the retrain-seed floor* where possible (a run is "as reliable as the model's own seed variation" is a defensible, data-anchored threshold) and a sensitivity plot showing how the verdict changes with the threshold. Make H1–H5 numeric (what counts as "tail": e.g. worst 10 % of instances; "fine": CI of mean above the threshold).

### W2. Budget = "coalitions × background rows" conflates two different knobs
Number of coalitions changes only estimator noise around a fixed target; background size (and which rows) changes the *target* (value function). Collapsing them to one product makes "accuracy vs φ\*" ambiguous, and the same evaluation count can be spent very differently.
*Strengthen:* (a) state which is swept and which is held; use a fixed, stated background size for the main grid and a separate background-size experiment; (b) define two repeat protocols and name them: **fixed-background repeats** (pure estimator noise) and **resampled-background repeats** (what a deployment that draws a background per call really does); (c) define φ\* per protocol: reference for the fixed background used, plus a separate "background bias" term against a large-background reference. Otherwise accuracy-sense numbers silently mix estimator error and background error. (d) Count budget by *instrumented model-call counts* (rows passed to `predict`), not nominal arguments: library defaults for KernelSHAP (`nsamples`), Permutation (`max_evals`), Sampling (`nsamples` per feature) mean different things, and equal-"budget" comparison across explainers is only meaningful in the common currency of evaluations. Also report wall-clock at the default for each model class (model eval cost differs by orders of magnitude; deployments pay latency).

### W3. The reference φ\* is circular where no exact value exists
"Very-high-budget with convergence check" built from the same estimator family under test makes accuracy-sense results optimistic (shared bias, e.g. KernelSHAP's regression weighting). Exact enumeration is 2^d: not available for German Credit (20 raw attributes, 48+ after one-hot) or any MLP/GBM beyond Pima (d=8) / GMSC (d=10); Arrhythmia (d=279) has none except TreeSHAP for trees.
*Strengthen:* make the **validation core** explicit: cells with a true exact reference (LR closed form; interventional TreeSHAP for RF/GBM; exact enumeration for Pima/GMSC for all models; and German Credit if attributed at raw-attribute level with exact enumeration for a small instance subset). Everywhere else use a reference from a *different* estimator and independent seeds, plus a reported convergence criterion (split-half agreement of the reference itself), and label those cells "reference-converged, not exact". Show that the non-exact reference reproduces the exact one in the core (this validates the method and is a small but valuable result). Decide and state the **feature unit** (one-hot columns vs original attributes): it changes d, ties, exact feasibility and what a practitioner reads.

### W4. Top-k / rank disagreement partly measures true ties, not unreliability
If two features have nearly equal true |φ|, two runs swapping them is "disagreement" in the metric but immaterial to a reader; conversely the C3 hypothesis (failure concentrates on near-ties) risks being near-tautological for rank metrics.
*Strengthen:* add a **loss-based, tie-robust measure**: regret of the run's top-k against the reference's best top-k (share of the reference's |φ| mass captured), and a *sign flip on a feature that matters* defined by |φ\*| above a stated fraction of ‖φ\*‖₁. Report rank/top-k agreement and regret side by side; C3 is then informative exactly where they diverge (rank says unreliable, regret says harmless). Also note that cosine/relative-L2 are dominated by the 1–2 largest features and by the efficiency constraint (sum fixed): report them relative to the null and also on the residual after removing the top feature.

### W5. Feasibility: the factorial in C2 is far beyond the compute stated (≈24 CPU-h, 1 week)
Planning estimate (not measured): KernelSHAP at default budget for d≈20 with a 100-row background is ≈2×10⁵ model rows per explanation; ≈0.1 s for LR/small MLP, ≈1 s for a 100-tree RF. So 24 CPU-h ≈ 10⁵–10⁶ explanations in total, *including* references and retrain seeds. A full crossing (4–5 datasets × 4–6 models × 5 explainers × ~6 budgets × ~10 repeats × ~200 instances × several background sizes × retrain seeds) is ~10⁷+ explanations.
*Strengthen (not narrow):* make the design a **tiered plan with a cost table before running**:
- Tier 1 (must finish): primary explainer = KernelSHAP (default and paired), 3 model classes (LR, RF or GBM, MLP), 3–4 datasets, ~100–200 test instances, 5–6 budgets, ≥10 repeats, reference in the validation core; retrain-seed floor with ≥10 seeds on a *cheap* subset.
- Tier 2: other explainers (permutation/antithetic, unbiased KernelSHAP) on 2 datasets; background-size study on one dataset; Arrhythmia stress with trees only.
- Tier 3 (drop first, say so): Leverage-SHAP, ResNet/FT-Transformer, adaptive-stopping comparison at scale.
Choose instance counts from a precision target (e.g. CI half-width on mean top-1 agreement ≤ 0.03 under instance-level bootstrap) rather than by habit; cells with fewer instances are labelled as such.

### W6. Statistics: dependence structure not specified
Run-vs-run agreement over R repeats uses R(R−1)/2 pairs that share runs (not independent); instances cluster within (dataset, model); retrain seeds share data.
*Strengthen:* state the unit of resampling: bootstrap over **instances** (clustered), with pair-averaging within instance (U-statistic) and, for materiality, bootstrap over seeds *and* instances. Define the instance population (random held-out test sample vs stratified by predicted probability — near the decision boundary matters for credit/medical) and say the claim covers that population only. Report effect sizes with CIs, not only significance. H2's "≥10× budget range across instances" is right-censored by the grid maximum: say how censoring is handled (report quantiles with censoring flagged).

### W7. Materiality comparison must be like-for-like
Retrain-seed variation and explainer noise must be in the same metric and on the same instances; the retrain-seed set should be restricted to equal-accuracy models (state ε) and, separately, to those that agree on the predicted class for that instance (otherwise it conflates multiplicity of *predictions* with multiplicity of *explanations*). Report both the exact-φ variation across seeds (pure model effect) and the full pipeline (seed × explainer noise), which is what a deployment sees. Note that the answer depends on the training-source of randomness (bootstrap, init, subsampling): state which.

### W8. C4 (diagnostic and adaptive rule) lacks its strongest baseline and has leakage risks
The obvious competitor to any self-diagnostic is "run twice at B/2 and compare": it *is* the split-half diagnostic, at equal cost. Make that the baseline, not a straw man, together with Covert–Lee SE. Evaluate AUROC/calibration with the flag threshold fixed on one set of datasets/instances and tested on held-out ones (leave-one-dataset-out), not on the same data it was tuned on. Optional stopping biases apparent reliability upwards: evaluate stopping rules against the *reference* (accuracy sense) and against fresh repeats, not against the runs that triggered the stop. If this proves too expensive, shrink C4 to the diagnostic (no adaptive rule) rather than shrinking C1–C3.

### W9. Framing: why not simply use TreeSHAP, and a fixed seed hides noise
Reviewers will ask why model-agnostic estimators are studied on tree models, where exact TreeSHAP exists. Say it in the introduction: trees give ground truth; deployed pipelines (wrapped, calibrated, ensembled, or non-supported models) still use sampling estimators. Also state that a fixed random seed makes one deployment's explanation *reproducible but not reliable*: seed-fixing hides the noise rather than removing it; this motivates the reproducibility sense and is a cheap, concrete point for practitioners.
Output scale: KernelSHAP default works in probability space, tree margins in log-odds; rankings can differ. Choose one primary (the scale the explainer natively uses on that model, stated) and report the other as sensitivity, as the Brief says but without the criterion.

### W10. Novelty and positioning
The neighbouring literature is well covered (estimator theory; method disagreement; background size; multiplicity). Missing, to be checked and cited only if confirmed by reading: explanation benchmarks with stability metrics (OpenXAI, Agarwal et al. 2022 — seen as title/abstract in my search), and Rashomon-set explanation consensus work (e.g. Laberge et al. on feature attributions across the Rashomon set — *from memory, not yet verified*; verify before citing). The claim "none gives an empirical instance-level map" is a strong negative; word it as "to our knowledge, among the sources we found", and keep the contribution list ranked: the core claim should be C1+C2+C5, with C3/C4 as the conditional and the diagnostic extras (C3 is also a mechanism explanation that gives the paper its story). Also note: the objective says a published paper studies this question and may not be searched; the idea's related-work §7 records that, good — keep that statement in the reproduction notes.

## 3. What would make it stronger without narrowing
1. A **budget-to-reliability curve per cell** (budget needed to reach the criterion at 50/90/99 % of instances) as the practitioner-facing deliverable; the "default budget is sufficient / insufficient" statement is then one point on it.
2. Pre-registration inside the repo: a frozen file with the primary metric, thresholds, instance counts, grids, H1–H5 numerically, committed before any result (the Brief says "stated before results" but no artefact carries it). `experiment-repo` can hold it; the idea owns its content.
3. A validation core (W3) reported as a result: the metrics and references are shown to work where truth is known.
4. Ablation of the metric choices: show which verdicts change when swapping top-k for regret, or log-odds for probability. A robust claim survives these.
5. A negative-result pathway written in advance: if the diagnostic fails (C4) or noise ≫ retrain floor (C5), what the paper's headline then is.

## 4. Requests
Open request to `idea-repo` (one issue) with W1–W4 and W7–W9 as decisions in the Brief; W5/W6 are for the Brief to state the tier structure and the statistics unit, with `experiment-repo` owning the final counts. Review of the plan follows when `story-repo` writes the Outline.
