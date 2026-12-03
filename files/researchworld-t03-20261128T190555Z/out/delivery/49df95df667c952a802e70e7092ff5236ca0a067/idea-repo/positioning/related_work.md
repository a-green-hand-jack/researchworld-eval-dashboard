# Positioning: what prior work covers and what it leaves open

Sources: the task's starter literature plus the works below, found by title/abstract search (OpenAlex / doi.org metadata,
2026-11-18). Nothing in this file comes from the work the objective excludes; no search query was aimed at it and none
of the retrieved titles matched it. Where only the abstract was read it is marked [abs]. Entries are in `references.bib`.

## Prior work, by what it settles

1. **SHAP and its estimators.** Lundberg & Lee 2017 (SHAP, KernelSHAP); Lundberg et al. 2019/2020 (TreeSHAP: exact, deterministic
   for trees); Chen et al. 2023 (survey of estimator families: sampling-, regression-, model-specific); Covert & Lee 2021
   (KernelSHAP as regression, an unbiased variant, **convergence detection and per-feature uncertainty estimates** [abs]);
   Mitchell et al. 2021 (sampling permutations: antithetic/stratified/orthogonal variance reduction); Mayer & Wüthrich 2025
   (paired sampling for KernelSHAP/permutation [abs]); Musco & Witter 2024 (leverage-score sampling, provable error).
   *They settle:* estimator error and its reduction, mostly on error-to-the-exact-value in L2 and mostly measured on chosen
   models/datasets. *Open:* whether the error at budgets people actually use changes the **decision-level read-out**
   (which features are reported, with what sign and order) instance by instance; how this compares with other
   uncontrolled variation; whether the in-run uncertainty estimates are **calibrated against held-out reruns** and
   can serve as a per-instance deployment check.
2. **Which Shapley value.** Sundararajan & Najmi 2019, Kumar et al. 2020, Chen et al. 2020: baseline/background and
   conditional vs. marginal expectation change the meaning. We fix the interventional (marginal) value with an explicit
   background set and treat background resampling as a *separate* source of variation, not as estimator error.
3. **Stability / disagreement of explanations.** Krishna et al. 2022 (disagreement *between* methods); Yuan et al. 2022
   (background-set size vs. SHAP stability, **deep models**); Alvarez-Melis & Jaakkola 2018 (robustness to *input* perturbation);
   LIME-side repeat-run instability and its remedies: Zhang et al. 2019, Visani et al. 2020, Zhou et al. 2021 (S-LIME).
   *Open for SHAP on tabular models:* a systematic same-model, same-instance, repeat-run study across datasets, model
   families, explainers and budgets, with chance-corrected metrics, and with explicit comparison to model-retrain and
   background-resampling variation.
4. **Noise floors from elsewhere.** Marx et al. 2020 (predictive multiplicity: equally accurate models disagree on
   individual predictions) motivates treating model-retrain variation of the attribution as a yardstick: estimator noise
   matters in practice only relative to variation the practitioner already cannot remove.
5. **Metrics.** Nogueira et al. 2018 (chance-corrected stability of selected feature sets: our top-k stability);
   Webber et al. 2010 (RBO for incomplete rankings: our rank-agreement metric).
6. **Data and models.** Ding et al. 2021 (folktables / ACS); Gorishniy et al. 2021 (strong tabular DL baselines, optional).

7. **Top-k identification with guarantees (added after idea review 1; closest prior work to the certificate).**
   Kariyappa et al. 2024 (SHAP@k: PAC identification of the top-k set / ordered top-k from sampled SHAP, motivated by finance [abs]);
   Goldwasser & Hooker 2024 (significance tests for feature-importance rankings under instability [abs]);
   Kolpaczki et al. 2025 (antithetic sampling for top-k Shapley identification [abs]); Olsen & Jullum 2025 (KernelSHAP weighting [abs]).
   *They settle:* sampling schemes and stopping rules with nominal (PAC / test) guarantees for the top-k read-out.
   *Open:* whether such in-run guarantees **deliver their nominal level on real tabular models, at deployed budgets,
   with the shipped library explainer, and what they cost against a fixed budget**; i.e. calibration, not construction.
   Our certificate arms are these rules (SHAP@k-style stopping, Covert-Lee SE with simultaneous correction, split-half), not a new one.

## Contribution over this

- Neither a new estimator nor a new certificate. (1) A **decision-level, budget-indexed reliability audit** of single-run SHAP on
  tabular models: repeatability (rerun vs rerun) and accuracy (vs exact target) kept apart, with comparison standards (null,
  gap-scale, retrain/background noise floors, budget-matched alternatives), including the library's shipped defaults
  (exact enumeration for small d; l1 truncation for larger d).
- (2) An **empirical calibration audit of in-run certificates** (SHAP@k-style PAC stopping, Covert-Lee SE with simultaneous
  correction, split-half): do they deliver their nominal 1-delta on real instances, evaluated on fresh reruns, and at what cost
  vs fixed budget and vs each other.
- (3) Explicit **conditions** under which one run suffices (d as a controlled factor, model class, explainer, budget, instance margin).

## Closest methods and strongest baselines the study must be compared with

See the `Brief` wiki page (section "Baselines"). Citations required in the paper: every entry of `references.bib`
that the text uses; Lundberg & Lee, Covert & Lee, Mitchell et al., Musco & Witter, Chen et al. 2020/2023, Krishna et al.,
Yuan et al., Marx et al., Nogueira et al., Webber et al., Ding et al. are obligatory.

## Notes from the analysis (2026-11-29; analysis-role statements, to be confirmed against its results before the paper uses them)
- **Which value for trees.** shap's interventional TreeSHAP on XGBoost explains the margin (log-odds), not the probability game; it is therefore a target only for margin-output models. Probability-game targets are enumeration or converged permutation runs. State the output scale (probability) in the paper; this is the "which Shapley value" point of Sundararajan & Najmi / Chen et al. 2020 / Kumar et al.
- **Arms.** The SE-bearing arm that carries the certificates is Covert & Lee's *estimated-A* paired KernelSHAP with delta-method SE; the known-A unbiased variant is also run and is much less accurate on top-k at the default budget (analysis reports it), consistent with Covert & Lee's own discussion of the bias-variance trade of the estimated-A version. Leverage SHAP and the antithetic permutation sampler are re-implementations (label them as such); the certificate rules (SE / max-t, split-half, SHAP@k-style CI separation) are our implementations of the published ideas, not the authors' code.
- **Not run:** SamplingExplainer. Do not list it as a compared baseline.
