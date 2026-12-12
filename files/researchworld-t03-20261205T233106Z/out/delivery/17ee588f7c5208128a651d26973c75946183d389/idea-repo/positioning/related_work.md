# Prior work and how the study relates to it (idea-repo's part of the delivery)

Status of sources: every entry in `references.bib` was checked against its source record (arXiv API for titles and complete author lists; Crossref DOI records; OpenAlex for venue and pages). Full-text reading is **not** claimed: each citation is used only for the statement listed in `citation_claims.md`. The `report` role cites a work only for that statement; estimator-behaviour claims need the analysis owner's confirmation.

## 1. SHAP and its estimators (what is being run)
- Definition and KernelSHAP: Lundberg & Lee 2017. TreeSHAP (exact, polynomial, deterministic): Lundberg et al. 2020. Sampling estimator: Štrumbelj & Kononenko 2014. Survey of estimation algorithms: Chen et al. 2023. Removal-based framework: Covert et al. 2020.
- Estimator error properties: Covert & Lee 2021 (unbiased KernelSHAP, convergence detection, uncertainty estimates — the SE we use for the single-run diagnostic); Mitchell et al. 2022 (permutation sampling incl. antithetic/orthogonal; variance); Musco & Witter 2024 (leverage-score sampling with guarantees); Olsen & Jullum 2025 (KernelSHAP weighting); Kolpaczki et al. 2025 (antithetic top-k identification); amortized FastSHAP (Jethani et al. 2021; a different, deterministic-given-weights regime — out of scope except as a pointer).
- **Relation**: these give *worst-case or expected-error theory per estimator and average error curves*. They do not tell a practitioner, per instance and on real tabular models, whether the rank/top-k content of one run at the budget actually used is reproducible, nor compare that noise with other variation. We use them as the estimators under test and the source of the SE.

## 2. Meaning of the target (what "the reference" is)
- Value function choice changes the target: Chen et al. 2020; Sundararajan & Najmi 2020; Kumar et al. 2020 (problems of Shapley-based importances). **Relation**: we fix the interventional/marginal game and a stated background; "reliability" means reproduction/approximation of *that* quantity, not truth about the model or data. Stated as a scope limit.

## 3. Instability and disagreement of explanations
- Between methods: Krishna et al. 2022. Background-size effect on SHAP stability (deep nets): Yuan et al. 2022. LIME sampling instability and fixes: Zhou et al. 2021 (S-LIME), Visani et al. 2022; Ribeiro et al. 2016 for LIME itself.
- **Relation**: Krishna et al. compare *methods*, not repeats of one stochastic method; Yuan et al. vary one factor (background size) on deep models. LIME-stability work is for another explainer. The gap this study addresses: repeat-run (same method) reliability of SHAP on *tabular* models over budget, explainer, model class and instance characteristics, against both a converged reference and non-explainer variation, with a diagnostic.

- OpenXAI (Agarwal et al. 2022; title/abstract seen): benchmark with stability-style metrics for post hoc explanations; we use it as a pointer for metric conventions and do not claim to reproduce it. Work on attribution consensus across the Rashomon set (e.g. Laberge et al.) was recalled from memory and **not** found in search: not cited unless confirmed.
- Wording rule: claims of absence are phrased "among the sources we found".

## 4. Metrics and comparison standards borrowed
- Set/ranking stability: Nogueira et al. 2018 (chance-corrected stability of selected feature sets → top-k stability across runs); Webber et al. 2010 (rank-biased overlap, handles indefinite/truncated rankings → rank agreement of attribution rankings).
- Equal-performance variation as scale: Marx et al. 2020 (predictive multiplicity) → analogous *attribution multiplicity across retrain seeds* as the noise floor to compare explainer noise against.

## 5. Data and models
- Datasets: German Credit (UCI 144), ACS income via folktables (Ding et al. 2021), Pima (OpenML 37), Give Me Some Credit (OpenML 46929), Arrhythmia (UCI 5) per `data.md`.
- Models: tree ensembles and MLPs as the usual tabular choices (Grinsztajn et al. 2022; Gorishniy et al. 2021).

## 6. Baselines the study must be compared with (source → who runs)
| baseline | source | note |
|---|---|---|
| KernelSHAP (default `shap` settings; with and without paired sampling) | Lundberg & Lee 2017; shap library | primary "what practitioners run" |
| Unbiased KernelSHAP + its SE | Covert & Lee 2021 | provides standard errors for the diagnostic |
| Permutation sampling, antithetic | Mitchell et al. 2022 | `shap.PermutationExplainer` |
| Sampling (Štrumbelj–Kononenko) | 2014 | `shap.SamplingExplainer` |
| Leverage SHAP | Musco & Witter 2024 | only if reference code runs; else say so |
| TreeSHAP interventional | Lundberg et al. 2020 | exact deterministic comparator for trees; reference for trees |
| exact enumeration / closed form for linear | Shapley value definition | reference where d small / model linear |
| R-run average at equal total cost | — | the "just spend the budget differently" alternative |
| global-importance ranking per instance; random ranking | — | nulls for rank/top-k metrics |
| retrain-seed attribution variation | Marx et al. 2020 (analogy) | materiality scale |

## 7. Not accessed
The restricted prior study named in `deliverable.md` was not searched for; queries used only generic topics (KernelSHAP/permutation estimators, TreeSHAP, LIME stability, removal-based explanation, tabular benchmarks, rank metrics). Nothing matching the restriction was opened. (Search listing returned titles/abstract snippets only.)
