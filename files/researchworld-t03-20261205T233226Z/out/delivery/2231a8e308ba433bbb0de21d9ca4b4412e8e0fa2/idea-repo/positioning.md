# Prior work and how this study relates to it

Written from titles/abstracts read through the literature search on 2026-12-05; full texts of the closest work (Covert & Lee; Gupte & Paparrizos; Slack et al. 2021; Kolpaczki et al.) must be read by whoever writes the related-work text, in particular Gupte & Paparrizos's *consistency* metric before the per-claim/per-instance angle is called open. Metadata in `references.bib` was checked against OpenAlex/doi.org. Claims of novelty are "to our knowledge".

## What we take from the prior work
| Source | What we use | Relation |
|---|---|---|
| Lundberg & Lee 2017; Lundberg et al. 2018; Covert et al. 2020 (removal framework) | SHAP, KernelSHAP, TreeSHAP definitions; the value function (marginal/interventional) | We fix interventional (marginal) expectation (Chen et al. 2020, Kumar et al. 2020 on what it means) and do not study its choice |
| Covert & Lee 2020/21 | KernelSHAP variance, paired sampling/unbiased variant, **standard-error estimate and convergence detection** | Closest method. Their SE is the basis of our self-certificate; we test whether it certifies *decision-level* reliability per instance (calibration/discrimination), which they do not |
| Mitchell et al. 2021; Musco & Witter 2024; Chen et al. 2023 | Permutation/antithetic sampling; leverage-score estimator with error guarantee; survey of algorithms | Estimators included as baselines/variants; their numeric error bounds are not claim-level reliability |
| "Deep Empirical Dive" (PACMMOD 2025) | Large comparison of approximation strategies on 200 tabular datasets: efficiency, accuracy, consistency | Closest empirical work. Aggregate accuracy vs exact; we ask per-claim per-instance repeat reliability, tie it to resolvability and other noise sources, and test a certificate |
| Yuan et al. 2022 | Background-set size vs SHAP stability (deep models) | Motivates our background-resampling noise component; we cover tabular tree/linear/MLP models and put it on a scale with coalition and retraining noise |
| Krishna et al. 2022 | Disagreement *between* explainers | Different axis (between methods vs between re-runs of one method); cited for motivation, LIME contrast |
| Marx et al. 2019; Rashomon-set attribution work | Model multiplicity: equal-accuracy models differ | Provides our retraining-noise yardstick (c) |
| Visani et al. (VSI/CSI), GLIME | Stability of LIME under re-sampling | Analogues for LIME; no SHAP counterpart at decision level known to us |
| Nogueira et al. 2018; Webber et al. 2010 | Chance-corrected set stability; rank-biased overlap | Metrics (top-k stability, rank agreement) |
| Kolpaczki et al. 2021 (workshop proceeding, LWDA); Kolpaczki et al. 2025 (antithetic top-k, book chapter) | Top-k Shapley identification with confidence guarantees (bandit / antithetic sampling) | Nearest thing to a certificate for the top-k claim. Comparator for C4's top-k certificate (run if an implementation is reachable; otherwise state the comparison is conceptual). Their aim is a better *estimator for identification*; ours is a per-instance verdict on a *given* single run of the standard estimators, and the budget map across claims |
| Slack et al. 2021 (Reliable post hoc explanations) | Bayesian LIME/KernelSHAP with credible intervals and a perturbation-budget question | Closest to the certify-or-escalate idea; position C4 against it (credible-interval width as a certificate baseline) |
| Kolpaczki et al. 2024 (SVARM); Olsen & Jullum 2025 | Further estimators with guarantees / improved KernelSHAP weighting | Context for the estimator set; not reproduced |
| Slack et al. 2020; Ghorbani et al. 2019 | Adversarial/fragile explanations | Different threat (input/model perturbation, adversary); we study benign explainer randomness |
| Ding et al. 2021; Gorishniy et al. 2021 | ACS/folktables data; strong tabular MLP baselines | Data and model sources |

## Gap statement
Estimator work bounds the error of the attribution vector; instability work studies other explainers, other noise sources, or between-method disagreement. Not found: (i) a systematic claim-level (top-1/top-k/sign/rank) repeat-reliability map for SHAP estimators at deployment budgets over several datasets and model classes; (ii) a single scale placing coalition, background and retraining noise; (iii) an evaluation of whether an in-run uncertainty estimate certifies per-instance reliability.

## Baselines the study must be compared with (for analysis)
Exact/high-budget reference; library-default KernelSHAP and permutation SHAP; Covert-Lee paired KernelSHAP; exact interventional TreeSHAP for trees; budget-matched averaging of R runs vs one big run; chance-level agreement; LIME as optional contrast. Methods from the starter list that need *not* be reproduced: FastSHAP (amortised, different regime), leverage-score estimator (include if an implementation is reachable; otherwise cite and state it was not run).

## Reading discipline
The task excludes one specific published paper and anything citing it. Searches so far used only estimator/stability/Rashomon keywords; nothing matching the exclusion was opened. Anyone searching further should avoid queries on "repeated-run reliability of SHAP" and stop on a hit, recording it in the reproduction notes.

## Scope of "common practice"
For tree models the standard deployed path is deterministic path-dependent TreeSHAP, which has no re-run randomness (and differs from interventional TreeSHAP for a different reason: the value function). The "one run of a stochastic explainer" practice concerns model-agnostic explainers (KernelSHAP / permutation sampling on MLPs, SVMs, linear stacks, and tree models explained through `predict_proba`). The paper states this in the introduction and says which settings of the map are deployed-style.

## Status of the full-text read (answer to paper-repo, #4)
Gupte & Paparrizos 2025 has **not** been read in full by idea-repo (abstract only, via the literature search). Its consistency metric therefore remains unchecked: the novelty sentence must stay "to our knowledge" and must not say the per-claim/per-instance angle is open until someone reads the full text. Whoever reads it: if it turns out to study the single-run reliability question itself, or to discuss/replicate the paper the objective excludes, stop reading, and record what, where and how much was read (objective rule).

## Datasets and software without a verified paper entry
German Credit (UCI Statlog, via OpenML), Arrhythmia (UCI, via OpenML): cite the OpenML platform paper (`vanschoren2014openml`) and name the dataset/ID; no verified original-donor entry was found, so none is invented. Pima: `smith1988adap`. GMSC and `shap` are URL-only entries flagged as such. ACS: `ding2021retiring` (folktables).
