# Prior work and how the study relates to it

Status marks: [S] in the task's starter list, [F] found by literature search (title/abstract read; full text to be read by the report role before citing details), [K] standard reference, to be verified before it enters the bibliography.

## Estimators the study evaluates (and baselines)
- Lundberg & Lee 2017, Kernel SHAP [S] — the practised estimator; we study its repeat-run behaviour at deployment budgets.
- Covert & Lee 2021, *Improving KernelSHAP* [F, arXiv 2012.01536] — unbiased Kernel SHAP, convergence detection and uncertainty estimates. Closest method: gives per-run standard errors; it does not test whether they predict decision-level reproducibility across datasets/models. We use its estimator and its SE as the within-run diagnostic to be tested.
- Mitchell, Cooper, Frank, Holmes 2021, *Sampling Permutations for Shapley Value Estimation* [F, arXiv 2104.12199] — permutation/antithetic/QMC sampling; baseline estimator family (shap PermutationExplainer).
- Musco & Witter 2024, Leverage SHAP [S] — theory-backed estimator; baseline if code runs.
- Štrumbelj & Kononenko 2014, Monte-Carlo sampling Shapley [K].
- Lundberg et al. 2020, TreeSHAP [K] — exact interventional values for trees: ground truth for estimator error.
- Chen, Janizek, Lundberg, Lee 2020 [S] — interventional vs conditional value function; we fix interventional and say so.
- FastSHAP (Jethani et al. 2022) [F, arXiv 2107.07436] — amortized estimator, out of scope except as related work.
- "Understanding the Black Box: A Deep Empirical Dive into Shapley Value Approximations for Tabular Data" 2025 [F, doi 10.1145/3725420] — empirical accuracy of approximations on tabular data; closest empirical study of estimator accuracy. Difference: we measure instance-level decision reproducibility of a single run and its predictability, against retrain/background scales.

## Stability, disagreement, multiplicity (what the study differs from)
- Krishna et al. 2022 [S] — disagreement across explanation methods; one of our reference scales.
- Yuan et al. 2022 [S] — background-data size vs SHAP stability for deep nets; we treat background size/draw as one factor on tabular models and separate it from sampling noise.
- Slack et al. 2021, *Reliable Post hoc Explanations: Modeling Uncertainty in Explainability* (BayesLIME) [F, arXiv 2008.05030] — uncertainty for LIME/KernelSHAP-type explanations; motivates diagnosing reliability, differs in method and evaluation target.
- Marx, Calmon, Ustun 2020 [S] — predictive multiplicity; we use the analogue for explanations (retrain-seed variation) as a noise floor.
- Kumar et al. 2020, *Problems with Shapley-value-based explanations as feature importance measures* [F, arXiv 2002.11097] — conceptual limits of Shapley explanations; limits of what "reliable" can mean.
- Case studies on SHAP stability in applied domains (e.g. credit-card default, Risks 2025 [F]) — application-level, single dataset.

- Goldwasser & Hooker, *Statistical Significance of Feature Importance Rankings* [F, arXiv 2401.15800; abstract read] — closest on the problem: sampling-based attributions are unstable; hypothesis-test procedures with high-probability guarantees on the top-K set/order, validated on SHAP and LIME. We differ: an empirical, instance-resolved reproducibility map across models/datasets/budgets, near-tie-aware, calibrated against retrain/background noise; their test is a candidate diagnostic and baseline in C4 (if implementable).
- Alkhatib et al. 2024, *Estimating Quality of Approximated Shapley Values Using Conformal Prediction* [F, PMLR v230; abstract read] — conformal intervals for quality of approximated (FastSHAP-style) Shapley values; a procedure with coverage guarantee, not a map of single-run reproducibility of decisions.

## Measures
- Nogueira, Sechidis, Brown 2018 [S] — chance-corrected stability for top-k sets.
- Webber, Moffat, Zobel 2010 [S] — rank-biased overlap for incomplete rankings.

## Data and models
- Ding, Hardt, Miller, Schmidt 2021 folktables [S]; German Credit (UCI 144); Pima (OpenML 37); Give Me Some Credit (OpenML 46929); Arrhythmia (UCI 5).
- Gorishniy et al. 2021 [S] — tabular deep models (MLP/FT-Transformer), model-class choices.

## Gap statement (for the introduction)
Work on SHAP estimation reports average error vs. sample budget; work on explanation stability varies data, model or method. Procedure papers (Goldwasser & Hooker; Alkhatib et al.) give guarantees but not the empirical map. None answers the deployer's question: given one run at my budget, would a rerun tell the same story about *this* instance, and can I know it from the run? This study answers it with an instance-level, decision-level protocol, calibrates it against other noise in the pipeline, and tests a within-run diagnostic.

## Exclusion note
The task prohibits the specific published paper on this question and anything citing/discussing it. Searches so far used only estimator/stability topics; no such page was opened. Any accidental encounter must be logged in the reproduction notes.
