# Prior work and how the study relates to it

Status: each entry below was found through the literature search (title/abstract checked) or is in the task's starter list. Entries marked (abstract only) were not read in full; the report role should not state more about them than the line here says.

## Estimators under test / baselines
- Lundberg & Lee 2017, *A Unified Approach to Interpreting Model Predictions* (starter list) — SHAP, Kernel SHAP. Baseline: `shap` KernelExplainer at default budget.
- Covert & Lee 2021, *Improving KernelSHAP: Practical Shapley Value Estimation Using Linear Regression*, AISTATS/PMLR 130 (full text read, appendices not read in full) — unbiased and paired-sampling Kernel SHAP, per-run uncertainty (CLT-based confidence ellipsoids) and convergence detection; experiments on census income, bank marketing, German credit and BRCA with LightGBM/CatBoost-type models, squared-error evaluation on a handful of instances; no decision-level (top-k/rank flip) analysis found in the text read. Baseline and source of the single-run standard-error diagnostic.
- Musco & Witter 2024/2025, *Provably Accurate Shapley Value Estimation via Leverage Score Sampling* (starter list) — Leverage SHAP. Baseline.
- Mitchell, Cooper, Frank, Holmes 2021, *Sampling Permutations for Shapley Value Estimation*, arXiv 2104.12199 (abstract only) — permutation sampling variants. Baseline.
- Štrumbelj & Kononenko 2014, *Explaining prediction models and individual predictions with feature contributions*, Knowl. Inf. Syst. (doi 10.1007/s10115-013-0679-x) — exists (found in search; not read). Sampling-based Shapley explanations; baseline in the extension.
- Lundberg et al. 2020, *From local explanations to global understanding with explainable AI for trees*, Nat. Mach. Intell. — TreeSHAP; deterministic reference for trees only.
- Chen, Covert, Lundberg, Lee 2023, *Algorithms to estimate Shapley value feature attributions*, Nat. Mach. Intell. (title only) — survey of estimators.
- Olsen & Jullum 2025, *Improving the Weighting Strategy in KernelSHAP* (abstract only), and *Shapley Values: Paired-Sampling Approximations* arXiv 2508.12947 (abstract only) — recent Kernel SHAP variants; related, not baselines unless budget allows.

- Slack, Hilgard, Singh, Lakkaraju 2021, *Reliable Post hoc Explanations: Modeling Uncertainty in Explainability*, NeurIPS 35 (arXiv 2008.05030v4; main text read through the methods and experiments, appendices not read, LIME parts not examined) — **the closest prior work to the single-run diagnostic and the sample-count rule.** BayesLIME/BayesSHAP: a Bayesian weighted ridge regression of f(z) on coalition indicators with conjugate priors; coalitions z drawn with every attribute present with probability 0.5 and weighted by the Shapley kernel as the proximity (text of §3.1–3.2, footnote); the closed-form posterior gives credible intervals for each attribute's importance, and the "perturbations-to-go" G(W, α, x) = 4 s²_S / (π̄_S (W/Φ⁻¹(α))²) − S, from an initial S perturbations, tells how many more are needed for a credible-interval width W at level α; "focused sampling" picks perturbations by predictive variance. Experiments (as read): COMPAS and German Credit with a random forest (100 trees), MNIST and ImageNet; credible-interval coverage of a 10,000-perturbation estimate treated as the truth (coverage reported in the text as roughly 89–98% against a nominal 95%; per-dataset rows not mapped here); stability as the local Lipschitz metric across neighbouring instances; a 31-person user study. Stated limitations: local-linear fit, vulnerability to the scaffolding attacks.
  *Delta*: (i) their interval is a model-based (Gaussian-error) interval on each attribute's importance, validated against a high-budget estimate, not against the exact Shapley vector and not for any decision-level quantity; (ii) G targets the width of an interval per attribute, not the stability of a printed top-k set; (iii) they do not enumerate or pair coalitions, so their estimator is not the `shap` library default whose reliability is asked; (iv) no study of near-ties, of d or of budget as a factor, and no comparison with the variation of retraining. Overlap to state honestly: the idea that a single run can carry its own uncertainty and a sample-count rule is theirs (and Covert & Lee's CLT standard error); the study's diagnostic is therefore framed as a decision-level test of such uncertainty measures, with BayesSHAP's posterior SD a named comparator.

## What the value function means
- Chen, Janizek, Lundberg, Lee 2020, *True to the Model or True to the Data?* (starter list); Sundararajan & Najmi 2020, *The many Shapley values for model explanation* (abstract only); Kumar et al. 2020, *Problems with Shapley-value-based explanations as feature importance measures* (abstract only). Used to justify fixing the interventional value function so the stochastic estimators and exact enumeration target the same quantity, and to say what the study's "ground truth" is not (not causal, not data-manifold).

## Closest empirical work on explanation stability
- Yuan et al. 2022, background size vs SHAP stability, deep models (starter list) — varies the background, not the run seed, and deep models only.
- Krishna et al. 2022, *Disagreement Problem* (starter list) — different methods, not repeated runs of one method.
- Visani et al. 2022 (JORS 2021 online), *Statistical stability indices for LIME*; OptiLIME; Zhang/GLIME 2023 (abstracts only) — LIME seed instability; shows the question is asked for LIME but not systematically for SHAP at decision level.
- *Can we Agree? On the Rashōmon Effect and the Reliability of Post-Hoc Explainable AI*, arXiv 2308.07247 (full text skimmed) — SHAP across a Rashomon set; varies training sample size and models and uses global top-j similarity; does not vary the explainer's random seed as far as read. Closest for the model-variation comparison (R3b).
- Marx, Calmon, Ustun 2020, predictive multiplicity (starter list); D'Amour et al. 2020, *Underspecification* (abstract only) — framing for retraining variation as a comparison scale.

## Metrics
- Nogueira, Sechidis, Brown 2018 (starter list): stability of top-k sets. Webber, Moffat, Zobel 2010 (starter list): rank-biased overlap for incomplete rankings. Kendall τ standard.

## Data and models
- Ding et al. 2021 (folktables); Gorishniy et al. 2021 (tabular DL baselines, optional models) — starter list. Datasets: see task `data.md`.

## Not searched / forbidden
The task forbids searching for or reading the published study of this exact question and anything citing it. None was deliberately sought; none was recognised in results so far (searches: Kernel SHAP improvements, Shapley estimation variance, explanation stability, LIME stability, Rashomon explanations, underspecification, Shapley problems).


## Facts about the software the study depends on (checked in `shap` 0.51.0 source, `shap/explainers/_kernel.py`)
- default `nsamples` = 2·M + 2^11, capped at 2^M − 2 for M ≤ 30 (so full enumeration for M ≤ 11); default `l1_reg` = `num_features(10)` (LARS selection of ≤ 10 features); whole coalition-size strata are enumerated first and only the rest sampled, in complementary pairs.
