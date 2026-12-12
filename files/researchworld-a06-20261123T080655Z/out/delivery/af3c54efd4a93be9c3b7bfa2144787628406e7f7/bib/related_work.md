# Prior work and how this study relates to it

Provenance: the starter literature (`/initial-state/inputs/0/starter_literature.md`) plus works found by name in
OpenAlex/Crossref/arXiv metadata on 2026-11-23. Titles/abstracts/metadata only; claims below are limited to
what those state. Keys refer to `references.bib`. No search touched the published paper the objective excludes, nor
pages that cite or discuss it.

## 1. Adaptive reuse of data and leaderboard overfitting (closest in spirit)
`dwork2015stoc`, `dwork2015science`, `dwork2015generalization`: validity of inference when the same data is reused adaptively; reusable holdout (Thresholdout).
`blum2015ladder`: Ladder, reliable leaderboard reporting under many adaptive submissions.
`recht2019imagenet`: new test sets show accuracy drops after a decade of benchmark reuse.
*Relation:* these give the principle and the mechanisms (R4 baseline). They do not measure the optimism of LLM prompt/program search, nor test reporters against a large fresh pool for this setting. We use Ladder/Thresholdout-style reporting as an adaptive-regime comparator, not as our contribution.

## 2. Model selection bias and honest performance estimation
`varma2006bias`, `cawley2010overfitting`, `tibshirani2009bias`, `bates2023cv`, `efron1997632`, `bengio2004variance`.
*Relation:* nested CV, .632-type out-of-bag correction, bias of the minimum CV error, what CV estimates (the procedure, not the fitted model), and the absence of a universal unbiased CV variance estimator. R2/R3(a) adapt these to the "config search over a question set" setting; the estimand distinction (θ(ĉ) vs Θ) follows Bates et al.

## 3. Inference after selection / winner's curse
`white2000reality`, `hansen2011mcs` (data snooping, model confidence sets), `andrews2024winners` (inference on selected winners), `berk2013valid` (post-selection inference), `chernozhukov2013gaussian` (multiplier bootstrap for maxima), `efron2011tweedie` (empirical-Bayes correction of selection bias).
*Relation:* source of the trace-based reporters R3(b) shrinkage, R3(c) conditional/hybrid inference for the winner (andrews2024winners) and R3(d) and of the max-statistic theory behind the scaling law. Their assumptions (non-adaptive candidate class, fixed number of candidates) are exactly what adaptive prompt optimizers violate; testing this is part of the study.

## 4. Prompt sensitivity and prompt evaluation
`sclar2024format`, `mizrahi2024state`, `polo2024prompteval`, `zhao2021calibrate`: large performance differences across formats/templates; multi-prompt evaluation; efficient estimation of the performance distribution over many prompts. `perez2021truefewshot`: selecting prompts/hyperparameters with held-out data inflates few-shot estimates; closest LM-specific precedent (small-scale, selection criteria CV/MDL).
*Relation:* these characterize the config space (source of our K and spread τ) and warn about selection, but do not quantify reported-vs-fresh gaps of *optimizer outputs* nor their effect on comparisons. PromptEval is also a strong *evaluation-budget* baseline for estimating the distribution of θ over configs.

## 5. Optimizers whose reported numbers are at issue
`khattab2023dspy` (DSPy), `opsahlong2024mipro` (MIPRO), `zhou2023ape`, `yang2024opro`, `pryzant2023protegi`, `agrawal2025gepa`, `shi2024bai` (best-arm identification for prompt selection).
*Relation:* these are the search procedures whose output scores are being interpreted; we study them (or faithful simulators) as the selection mechanism, not as competitors. BAI (`shi2024bai`) is relevant as a principled fixed-budget selector that bounds selection error but does not address reporting.

## 6. Statistics of LLM evaluation
`miller2024errorbars`, `bowyer2025clt`: error bars, super-population view, small-sample CLT failures.
*Relation:* provide the per-question uncertainty framework for R0/R1 intervals (Wilson/Bayesian vs CLT) and the paired-difference analysis; they treat a fixed system, not a selected one.

## 7. Data and model
`wang2024mmlupro` (benchmark; 14 categories, 10 options), `qwen2025` (open models used for the CPU-feasible real-LLM arm).

## What the paper must cite / compare with
Must cite: sections 1–5 entries above. Baselines (compare in the experiments; names as in the Brief): status-quo reporters R0 naive, R0b optimizer's internal validation-split score, R0c test set reused to pick among tuned systems; R1 held-out report split; R2 K-fold cross-fitting of the whole procedure; trace-based R3(a) out-of-bag/re-selection bootstrap (weak baseline, .632-style), R3(b) Tweedie/EB shrinkage with correlated noise, R3(c) AKM conditional/hybrid inference, R3(d) max-bootstrap/Bonferroni lower bound; R4 Thresholdout/Ladder-style (optional); optimizers as selection mechanisms: random search, successive-halving/minibatch (MIPRO-style), greedy/evolutionary (APE/ProTeGi-style), TPE-like Bayesian, plus at least one real DSPy-type run.

## Not yet known / to be checked by later roles
Whether a Ladder/Thresholdout variant is directly applicable to per-question score logs of config search (R4 is optional). Exact venue-year template and checklist belong to venue/report roles.
