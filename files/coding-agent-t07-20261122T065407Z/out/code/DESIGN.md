# Design (written before the main grid; updated only with a dated note)

Question: given source-model item responses Y_src (S x N, binary) and a budget of n << N items,
choose the n items and an estimator for the *finite-population* accuracy Z_m = (1/N) sum_i Y_mi of a new
(target) model m. Estimand: Z_m of the full benchmark (N items fixed; the benchmark is the population).
Metrics: MAE, RMSE, signed bias (x100 accuracy points) over target models; Spearman/Kendall across target
models (per subset draw); all averaged over subset draws, then over splits.

Framing: survey sampling with auxiliary information (source-model responses are item-level covariates).
Estimators are either design-based (unbiased under random item sampling regardless of the model) or
model-based (consistent only if the source-trained model transfers to the target).

Target-model splits (source = remaining models; dedup identical-name rows first):
 random (10 reps, 20% targets), family (5 reps, GroupKFold by org prefix), top50/top20/top10 (targets = top
 q of models by full accuracy: extrapolation / shift dose-response), bottom20 (extrapolation downward).
Budgets n in {10,20,50,100,200}. Subset draws R=20 (R=10 for k-means designs).

Methods (design -> estimator):
 SRS-mean (random baseline); Strat-mean (stratified by source difficulty); Anchor-resp-mean (Vivek et al.
 style, k-means on source response vectors, cluster-size weights); Anchor-IRT-mean; pIRT (random + IRT MAP
 ability, tinyBenchmarks p-IRT formula); tinyB (IRT-anchor + gp-IRT blend); Info-pIRT (D-optimal item
 information design, metabench-flavoured); Reg (random subset -> ridge regression of source full score on
 subset responses, Pacchiardi-flavoured); proposed CAL = calibrated model-assisted (difference/GREG-type)
 estimator with free target-specific intercept on top of source-trained IRT item features, with random,
 stratified or anchor designs. Reference: n=0 "source mean".
Hyperparameters (IRT dim d in {1,2,4,8}; CAL ridge) are chosen per split ONLY from source models with an
inner split of the same kind as the outer split (random->random, top->top, ...).

Analysis -> grid property: paired comparison across methods needs same (split, draw index, targets): yes
(same targets; draws indexed identically, subsets differ by design). Bootstrap over target models and over
benchmarks: per-target predictions are stored. Shift dose-response needs top50/20/10: yes.
Seeds: seed = hash(benchmark, split_type, rep, method, n) via numpy SeedSequence; recorded in result files.
Known-answer tests: SRS error std vs finite-population formula; logistic solver vs sklearn; MIRT gradient
check; rank-metric null (shuffled predictions -> ~0). See code/tests.py.

## Update 2026-11-22 (after pilots on bbh / ifeval / mmlu_pro, before the full launch)
Pilot-driven changes: (i) p-IRT with a N(0,1) ability prior collapses under extrapolation (bias -10..-17 pts on
bbh top20) -> the prior precision is now tuned on source models (pen_t grid {1,.1,.01}) so the baseline is
not handicapped; (ii) per-target calibrated (free intercept) logistic fit = CAL; (iii) SAME = IRT-MAP model +
shrunken out-of-fold discrepancy correction; (iv) STACK = ridge regression of the sample on source-model
responses with LOO correction; (v) SAC = select among {SAME, CAL, STACK, SRS} by out-of-fold Brier on the sample.
Pilot showed no single estimator wins everywhere; the grid reports all of them (no method dropped post hoc).
Methods stored: srs, mean@strat, anchor_resp, anchor_irt, pirt, tinyb, info_pirt, reg, same, cal, stack_diff,
stack_model, sac (+ @strat variants of the last five), source_mean (n=0).
Hyper-parameters (IRT d in {2,4,8}, pen_t, pen_cal, gp-IRT bias constant) chosen per split from source models only.

| planned analysis | grid property needed | present? |
|---|---|---|
| paired method comparison vs SRS per target | same targets, same split; per-target errors stored | yes |
| shift dose-response | random, family, top50, top20, top10, bottom20 on same benchmarks | yes |
| budget curve | n in {10,20,50,100,200} for every method/cell | yes |
| uncertainty over benchmarks | 13 benchmarks (7 OpenLLM, 6 HELM), per-benchmark results kept | yes |
| uncertainty over target models | per-target mean errors stored (bootstrap) | yes |
| uncertainty over subset draw | R=20 (SRS/strat), R=10 (k-means), deterministic info design R=1 | yes |
| family split | needs model names: OpenLLM + HELM files with 83 rows; legalbench (79 rows) has none | legalbench: no family split |
| ranking metrics | Spearman/Kendall per draw over targets (T>=8) | yes |
Seeds: numpy SeedSequence-free sha256(key) -> default_rng; key = (stage, bench, kind, rep, n, design).
Variance sources: subset draw (varied), target-model set (varied via 10 random reps / 5 family folds; fixed for
top/bottom), IRT fit init (fixed seed per task), hyper-parameter selection (inner split fixed per task),
finite benchmark pool (not varied; conditional on benchmark).
Measured cost (single core): ifeval top20 110 s, mmlu_pro top20 404 s -> full grid est. <= 20 CPU-h.
Known-answer/null tests: code/tests.py, output results/tests_output.txt (all PASS at launch).
