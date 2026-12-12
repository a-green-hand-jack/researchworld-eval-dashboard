# Prior work and positioning (idea-repo's delivered part)

Status of each source: **checked** = found by literature search in this turn (title/abstract read, identifier below); **starter** = from `starter_literature.md`; **to check** = recalled, must be verified before citing.

## Estimators of Shapley feature attributions (what is being run repeatedly)
- Lundberg & Lee 2017, A Unified Approach to Interpreting Model Predictions, NeurIPS (arXiv 1705.07874) — starter/checked. KernelSHAP; the practice under study.
- Covert & Lee 2021, Improving KernelSHAP, AISTATS/PMLR 130 (arXiv 2012.01536) — checked. Unbiased KernelSHAP, convergence detection and uncertainty estimates: closest to our per-instance diagnostic (baseline).
- Mitchell, Cooper, Frank, Holmes 2022, Sampling Permutations for Shapley Value Estimation, JMLR (arXiv 2104.12199) — checked. Permutation/antithetic sampling.
- Musco & Witter 2024/25, Leverage Score Sampling (arXiv 2410.01917) — starter/checked. Estimator with error guarantees; included as an estimator.
- Chen, Covert, Lundberg, Lee 2023, Algorithms to estimate Shapley value feature attributions, Nat. Mach. Intell. (doi 10.1038/s42256-023-00657-x) — checked. Overview.
- "A Unified Framework for Provably Efficient Algorithms to Estimate Shapley Values", NeurIPS 2025 (doi 10.52202/085713-5500) — checked (title/abstract).
- Štrumbelj & Kononenko 2014, Explaining prediction models and individual predictions with feature contributions, Knowledge and Information Systems (published online 2013, vol. 41; doi 10.1007/s10115-013-0679-x) — checked via Crossref (metadata only).
- Lundberg, Erion, Chen et al. 2020, From local explanations to global understanding with explainable AI for trees, Nat. Mach. Intell. (doi 10.1038/s42256-019-0138-9) — checked via Crossref (metadata only). TreeSHAP; deterministic alternative / exact reference (interventional variant only).
- Fast TreeSHAP (arXiv 2109.09847), Understanding Interventional TreeSHAP (arXiv 2209.15123) — checked; relevance: exact interventional reference for trees.
- Chen, Janizek, Lundberg, Lee 2020, True to the Model or True to the Data? (arXiv 2006.16234) — starter. Fixes our value function (interventional, "true to the model").
- Kumar et al. 2020, Problems with Shapley-value-based explanations as feature importance measures, ICML (arXiv 2002.11097) — checked. Scope: we study estimation noise, not these conceptual issues.

## Explanation (in)stability and disagreement
- Krishna et al. 2022, The Disagreement Problem (arXiv 2202.01602) — starter. Between-method disagreement; our estimator-noise question is the within-method counterpart.
- Yuan et al. 2022, background data size and SHAP stability for deep models (arXiv 2204.11351) — starter. Closest in spirit (stability vs. a budget knob) but DL-only and background-only; we cover tabular model classes, coalition budget, and decision-level metrics.
- Alvarez-Melis & Jaakkola 2018, On the Robustness of Interpretability Methods (arXiv 1806.08049) — checked. Input-perturbation robustness, a different axis.
- Visani et al. 2021, Statistical stability indices for LIME, JORS (doi 10.1080/01605682.2020.1865846) — checked. LIME repeat-run stability; analogue for LIME, not SHAP.
- Zhou et al. / GLIME (NeurIPS 2023, doi 10.52202/075280-1573) — checked. LIME seed instability and its fix.
- Slack et al. 2020, Fooling LIME and SHAP, AIES (doi 10.1145/3375627.3375830) — checked. Adversarial, out of scope; motivates high-stakes concern.
- Ribeiro et al. 2016, "Why should I trust you?" (arXiv 1602.04938) — checked.
- Marx, Calmon, Ustun 2020, Predictive Multiplicity in Classification (arXiv 1909.06677) — starter. Yardstick: variation from model retraining.

## Metrics and statistics
- Nogueira, Sechidis, Brown 2018, JMLR 18(174) — starter. Chance-corrected stability of top-k sets.
- Webber, Moffat, Zobel 2010, Rank-biased overlap, ACM TOIS 28(4) — starter. Top-weighted rank agreement.
- Hierarchical (multi-level) bootstrap for nested data: Saravanan, Berman, Sober 2020, arXiv 2007.07797 — checked. Basis for CIs over instances × models × datasets (any equivalent text accepted).

## Data and models
- Ding, Hardt, Miller, Schmidt 2021, Retiring Adult (folktables), NeurIPS — starter.
- Gorishniy et al. 2021, Revisiting Deep Learning Models for Tabular Data, NeurIPS — starter. Motivates including a neural model; tree ensembles and MLP are the CPU-feasible choice.

## Handoff to analysis (experiment-repo): baselines and how they are sourced
Run as published where possible: shap library KernelExplainer (paired sampling default, nsamples="auto"), PermutationExplainer; unbiased KernelSHAP and Leverage SHAP from the authors' public code or a re-implementation from the paper (report if it departs from the paper); exact references: enumeration (d ≤ ~20 with small background or per-instance cap), interventional TreeSHAP via shap `TreeExplainer(feature_perturbation="interventional")` with the same background. Tell idea-repo which baseline cannot be run as published.

## Added after idea review 1 (title and abstract read; not read in full)
- Olsen & Jullum 2025, Improving the Weighting Strategy in KernelSHAP (doi 10.1007/978-3-032-08324-1_9): deterministic instead of stochastic KernelSHAP weights, lower variance, 5–50 % fewer evaluations at equal accuracy. An estimator variant; extension-tier baseline.
- Kolpaczki, Nielen, Hüllermeier 2025, Antithetic Sampling for Top-K Shapley Identification (doi 10.1007/978-3-032-08324-1_6): CMCS sampler for top-k identification; abstract states that quality for approximating all values does not necessarily transfer to top-k identification. Supports decision-level metrics; a possible extension-tier estimator.
- Cohen, Byon, Huan 2023, To Trust or Not: Towards Efficient Uncertainty Quantification for Stochastic Shapley Explanations, PHM Society (doi 10.36001/phmap.2023.v4i1.3694): uncertainty of stochastic Shapley estimates for a single prediction, industrial prognostics. Closest in spirit to our diagnostic; to be compared in the paper.
- Alkhatib et al. 2024, Estimating Quality of Approximated Shapley Values Using Conformal Prediction, PMLR 230 (https://proceedings.mlr.press/v230/alkhatib24a.html): conformal prediction intervals for similarity between an approximated and the ground-truth explanation, whole-explanation validity, difficulty-estimation functions; evaluated on approximators such as FastSHAP. Compare with the diagnostic; it needs ground-truth values for calibration (as stated in the abstract).
- Muschalik et al., shapiq: Shapley Interactions for Machine Learning (arXiv 2410.01649; author list to confirm) — checked (title); alternative implementation only.
- Saravanan et al. hierarchical bootstrap is used per dataset only (see Brief: no across-dataset CI claimed).

## Independence
No search for the paper barred by the objective was made; none of its mirrors/citing pages was visited.
