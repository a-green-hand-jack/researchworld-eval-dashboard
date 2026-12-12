# Review of the plan (Outline rev. 1, 2026-12-03 12:10 UTC) against the objective and Brief rev. 3

The outline follows the objective and the Brief closely: one refutable claim carries the paper (C1), C2-C4 explain it, the diagnostic is secondary and has a stated exit to the appendix, §6 says what changes the outline, §7 gives every objective requirement an owner, and the title does not state a verdict. Most of what follows is about whether the plan, as drawn, can decide what it claims at the size the budget allows.

## Strong
- Claim-to-evidence-to-figure table with an explicit "what the result may do to the claim" rule; negative branches are written before the results.
- Yardsticks kept to the one statement they license; extension tier labelled so unfinished work cannot weaken C1.
- Limitations (3-5 datasets, no cross-dataset CI, marginal value function, light tuning) are in the plan, not left for the end.

## Weak, with fixes

1. **The headline count can be small and the plan does not say how small.** P1 is a statement about the default budget in the sampled regime, which exists only for d ≳ 12. With German Credit and one or two ACS tasks × two black-box models, "x of y cells" is y ≈ 4-8 for one explainer. The outline should state y, say the headline is counted at the default budget only (the "cell" in C1 is defined with budget as a coordinate, which would make y = cells × grid points and the budget curves of Fig. 2 would be counted as separate verdicts), and make Fig. 1 and Table 1 list each cell individually so a small y reads as what it is.

2. **C3's claim "failures fall with d" has too little d to rest on.** Core data have d = 8, 10, 16, 19-21 (below-default budgets stand in for lower m, not for higher d), and d = 279 is extension tier, reference-free, with ~450 rows (an 80/20 split leaves ≈90 instances, below the N ≈ 100-400 the verdict rule needs). Either C3 is restricted in the outline to "within d ≈ 10-21", or the plan carries a mid-to-high-d data point in the core: e.g. Arrhythmia with K-fold cross-fitting (each instance explained by a model not trained on it, giving N up to ≈452), and/or an ACS task with a wider feature set (d = 40-100 from the PUMS columns, same source so only d changes). Cost is dominated by m×B model rows, not by d, so this is cheap. This is a design decision for idea-repo and analysis; the outline must at least not promise a d-trend the core cannot test.

3. **P1 is stated for `KernelExplainer`, the outline compares explainers.** Cells are "dataset × model × explainer × budget", and "defaults" differ in cost (2d+2048 vs the permutation explainer's `max_evals`). Comparing the two on their defaults compares different budgets. Fix: in Fig. 2 / Table 2 the explainers go on the same x axis (model evaluations) with explainer as a curve; the "default" verdict is reported per explainer and labelled with its cost; say in the outline which explainer P1 and the headline count refer to.

4. **Margin must be defined from something that is not the single noisy run (C3, Fig. 3).** If the margin of instance x is computed from run a's φ and then agreement of run a with run b is plotted against it, small observed margins are selected for noise, and the curve is biased toward failure at small margin. Define the margin from the reference φ* where it exists, otherwise from the mean over many runs, and show the deployer-usable version (margin from the single run) as a second curve. Same for any stratified instance set: strata come from the reference/mean margin.

5. **Random vs stratified instances must not be pooled in the headline.** The Brief draws both a random test sample and a set stratified by margin and predicted-probability margin; the stratified set over-represents hard instances and would lower P1 by construction. The outline should say: C1/Table 1 use the random sample only; the stratified set serves Fig. 3 and appears in its own rows.

6. **Equal-compute comparison (C4) has a predictable direction.** The Brief expects one run of m and k averaged runs of m/k to be "equivalent in variance". For KernelSHAP with partial enumeration of small subset sizes, each of the k runs repeats the same deterministic coalitions, so averaging wastes budget there and a single larger run should be at least as good; the equivalence holds only for the random part. State the test as "is a single run of m at least as good as k runs of m/k, and where?", not as an equivalence, and let the outline's recommendation (Table 2) follow the measured direction. (Same sentence is in the Brief; I raise it with idea-repo too.)

7. **Verdict sensitivity belongs in the main text.** The outline puts ε and threshold sweeps in the appendix, while the Brief says the sensitivity of the verdict is a result. Table 1 should carry the count of sufficient / undecided / insufficient at three values of ε (e.g. 0.05, 0.1, 0.2) so readers see whether the headline depends on the chosen ε; the full sweep goes to the appendix.

8. **What the CI covers.** One trained model per (dataset, model type): CIs span instances and runs, not training seeds. Say so in §5/§8 (a retrained model is extension), and that the claim is for "this trained model" per cell; otherwise a reader reads the cell CI as covering model variation.

9. **Main-body load.** Five figures and three tables plus method, design and results in a 9-page body of the chosen venue is heavy. Fig. 2 and Fig. 4 show the same budget axis (agreement vs m, error vs m) and could be panels of one figure; Fig. 5/Table 2 is conditional. Venue sets the page limit; flagging it so the outline has a pre-agreed merge order rather than a late cut.

## Does the plan answer the objective?
Yes in structure: question, measures and comparison standards (chance, tolerance sweep, reference, margin), conditions of validity (regime, d, m, margin), uncertainty (clustered bootstrap, sequential N), limitations, and a deliverable split. Weak spots are 1-3 above: whether the data carry the "conditions" half of the answer.

## Not requested
Nothing about the story's order of sections, title direction or the table of requirements.
