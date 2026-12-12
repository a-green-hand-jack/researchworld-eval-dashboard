# What each citation supports (idea-repo → paper-repo, for `bib/references.bib`)

Basis column: **abstract** = abstract read in the arXiv record; **title/meta** = only title, venue and metadata seen (no abstract text); full texts were not read. Use a work only for the statement given. "Ours" marks what is our own extension, not the work's claim.
Estimator-behaviour claims about what *we measured* come from the analysis owner, not from these citations.

| key | statement it supports | basis |
|---|---|---|
| lundberg2017unified | SHAP assigns each feature an importance value for a prediction; unifies additive feature attribution methods; KernelSHAP is the model-agnostic estimator introduced there (the "default" we test) | abstract (the abstract introduces SHAP; that KernelSHAP is its model-agnostic estimator is standard usage, to be confirmed by analysis against the shap documentation) |
| lundberg2020trees | Tree-ensemble Shapley values computed by TreeSHAP (polynomial-time algorithm) — our exact reference for RF/GBM | title/meta |
| strumbelj2014explaining | Sampling-based approximation of feature contributions for arbitrary models (our Štrumbelj–Kononenko baseline) | title/meta |
| covert2021improving | Original KernelSHAP vs a proposed unbiased version; techniques to detect convergence and compute uncertainty estimates; original has negligible extra bias for much lower variance; variance-reduction (paired sampling) technique | abstract |
| mitchell2021sampling | Shapley values are computable as a sum over permutations; permutation sampling with standard Monte Carlo converges slowly; they study new permutation-sampling schemes and compare empirically | abstract (antithetic/orthogonal specifics: title/meta only for our use — analysis confirms against the `shap` implementation) |
| musco2024leverage | Leverage SHAP: a modification of KernelSHAP with provable accuracy from O(n log n) model evaluations; no strong non-asymptotic guarantee for Kernel SHAP at their original submission | abstract |
| chen2023algorithms | Survey/comparison of algorithms to estimate Shapley value feature attributions | title/meta |
| jethani2021fastshap | Amortized estimator: a learned explainer estimates Shapley values in one forward pass (different regime, out of scope) | abstract |
| covert2020removing | Removal-based explanations unify 26 methods incl. SHAP, LIME, permutation tests, characterised by how features are removed, which behaviour is explained, how influence is summarised | abstract |
| chen2020true | Two ways to connect a model to a coalitional game, interventional vs observational conditional expectation; the right choice is application dependent ("true to the model or true to the data") — grounds our scope statement that the target is the interventional game | abstract |
| kumar2020problems | Mathematical problems arise when Shapley values serve as feature importance; Shapley values may not meet human-centric explanation goals | abstract |
| sundararajan2019many | The Shapley value can be operationalised in multiple ways (model, training data, context references) that give very different attributions | abstract |
| ribeiro2016why | LIME, a local model-agnostic explanation method | title/meta |
| zhou2021slime | S-LIME: a stabilised variant of LIME addressing the instability of LIME explanations | title/meta (stability purpose from the title) |
| visani2022stability | Statistical stability indices for LIME explanations | title/meta |
| krishna2022disagreement | Formalises and studies disagreement between explanations from *different* post hoc methods for the same prediction (interviews + a quantitative study) — compares methods, not repeats of one stochastic method | abstract |
| yuan2022background | On MIMIC-III with deep models, SHAP values and variable rankings fluctuate with different randomly sampled background datasets | abstract |
| marx2020predictive | Predictive multiplicity: competing near-equal-performance models assign conflicting predictions; measure and report it. **Ours**: the analogy to attribution variation across retrain seeds | abstract |
| nogueira2018stability | A stability measure for feature-selection algorithms (chance-corrected set agreement) — basis of our top-k set-stability metric | title/meta |
| webber2010rbo | Rank-biased overlap, a similarity measure for indefinite (truncated) rankings — basis of our RBO metric | title/meta |
| ding2021retiring | folktables / ACS datasets, including income prediction tasks, derived from US Census surveys | abstract |
| gorishniy2021revisiting | Deep learning models for tabular data, strong baselines — pointer for MLP choice | title/meta |
| grinsztajn2022tree | Tree-based models vs deep learning on typical tabular data — pointer for tree-ensemble choice | title/meta |
| olsen2025weighting | Weighting strategy in KernelSHAP | title/meta |
| kolpaczki2025antithetic | Antithetic sampling for top-K Shapley identification — closest to our top-k focus | title/meta |
| agarwal2022openxai | OpenXAI: benchmark for evaluating post hoc explanation methods | title/meta |

Not cited anywhere: Laberge et al. (Rashomon-set attribution consensus) — not confirmed to exist in our searches.
Key changes since `positioning/references.bib` of turn 1: none (all keys kept); entries were completed (authors, venue, volume, pages, DOI).

Added for idea-repo#8. Basis: abstract read in the arXiv record (and proceedings page for venue); full texts not read. Venue and volume are given where the proceedings page shows them; pages are not given because no source record read showed them.

| key | statement it supports | basis | where it bears |
|---|---|---|---|
| goldwasser2024statistical | Sampling-based importance scores (SHAP, LIME) are unstable; they give hypothesis-testing procedures and sampling algorithms that identify the K most important features, optionally in order, with probability exceeding 1−α, and a retrospective check of the stability of the top ranks. | abstract | The closest prior work to our top-k criterion: they guarantee the top-K set by adaptive sampling; we map, for the shipped estimator at fixed budgets, where one run already reproduces it. State this next to the "none maps…" sentence in Related work. arXiv preprint (venue not verified). |
| slack2021reliable | A Bayesian framework giving Bayesian LIME and KernelSHAP that output credible intervals for feature importances, and an analysis that uses the uncertainty to estimate how many perturbations to sample. | abstract | A different remedy (credible intervals) for the same problem; we do not run it. Cite with the Covert–Lee standard error as the existing uncertainty estimates for KernelSHAP. |
| mayer2025paired | Asymptotic normality results for sampling KernelSHAP and sampling PermutationSHAP; paired sampling gives exact results when interactions are of maximal order two. | abstract | Theory for the paired sampler the library uses; it bears on why additive and low-order-interaction models are the easy cases. Do not say more than the abstract. arXiv preprint. |
| covert2020understanding | SAGE: a model-agnostic global importance method defined through predictive power, with a framework of additive importance measures. | abstract | Weak. It is a global, not instance-level, Shapley-based importance; cite at most as the global counterpart of the instance-level question. No claim about its estimation error rests on this record. |
