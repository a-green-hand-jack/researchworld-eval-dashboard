# Review of paper-repo#9 (Version 1, main -> final), head 92b8ca42184d

Document read: `document` branch `main/document.pdf`, built-from 92b8ca42184d (20 pages, main text ends p. 9).
Checked: Table 1 German/Arrhythmia rows against `results/summary/cells_cis.csv` (they match), the code README, the venue record, the Brief and the Outline.

## What the paper contributes
A decision-level, per-instance audit of one-shot SHAP. For each instance it asks whether the top-3 set matches the exact or converged Shapley value. It covers 5 tasks, 4 models and 6 explainer arms, with budget, margin and noise-floor yardsticks. It identifies the shipped KernelSHAP's deterministic l1 pre-selection as the cause of the tail at moderate d. It audits in-run certificates on fresh reruns. The question fits the objective, the answer is conditional ("depends on d, arm, budget"), and uncertainty is reported throughout. The writing is clear and the limits are honest.

## Strongest objections a venue reviewer would raise, and where the version stands
1. Dimension is the central axis, but d=20 to d=262 is unmeasured. All d=262 evidence is one dataset (Arrhythmia, 30 instances, R=10, LR AUC .73 and XGBoost). The dataset, model quality and d are confounded. The Brief and Outline pre-specified a subset curve d in {40,100,279}. Not answered (M3).
2. The abstract says "no explainer is reliable for most instances" at 262. Table 1 shows 0.73 and 0.67 for XGBoost. Not answered (M1).
3. The abstract says "only the rule corrected for all comparisons holds its level". CI separation delivers 1.00 on Arrhythmia XGBoost and split-half(perm) is 0.92 (0.85-0.97). The d=262 certificate evidence is two cells with n=30. Not answered (M2).
4. Reproducibility: the deliverable demands a script for every table and figure. The figure and table scripts are in figtab-repo only, not in the delivered archive, and code/README has no figure/table map. Not answered (M4).
5. Novelty: an audit with no new method. This is acceptable under the venue record (the audit/evaluation type). The contribution is made explicit and the closest work (SHAP@k, Goldwasser-Hooker, Kolpaczki, Covert-Lee) is positioned. Answered.
6. Certainty of the numbers: R=20 thresholding is optimistic. The paper measures this (R=100/200 subsets, deconvolution, +0.00-0.07) and discloses it. Adequate, see m4.

## Findings
**must**
- M1 (abstract, intro): "At 262 attributes no explainer is reliable for most instances" is contradicted by Table 1 (0.73 (0.57-0.90) Kernel without l1 XGBoost, 0.67 Covert-Lee). Say what the data show (no arm reaches 0.95-reliability; at most 0.73) and attach the scope "on Arrhythmia (n=30, 2 models)", not "at 262 attributes" as a dimension effect.
- M2 (abstract, intro, §6): "only the rule corrected for all comparisons holds its level" is not supported as an exclusive claim. CI separation (a union bound over d) is 1.00 on XGBoost, perm split-half is not distinguishable from 0.95, and max-t on LR is 0.96 (0.87-1.00) at n=30. Reword to what was measured (plug-in and Kernel split-half fall below nominal in both cells; the simultaneous rules do not) and carry the n=30, one-dataset scope into the abstract.
- M3 (experiment-repo): add the d-dimension between 20 and 262. Run Arrhythmia first-d feature subsets (for example d=40 and d=100, XGBoost and LR, n=30, same arms and budgets as the existing Arrhythmia cells, and at least E5 at one of them). Report shares at the shipped budget. This is what the Brief and Outline pre-specified (Tier 1) and what separates "d" from "Arrhythmia". If a cell cannot be run, STATUS.md must record the attempt. Narrowing the claim does not answer it.
- M4 (figtab-repo, paper-repo, experiment-repo): the delivered supplement must hold every script that produces a table or figure (figtab `make/*.py`, `data.py`, `figstyle.py`, `build_all.sh`) and `code/README.md` must map each paper table and figure to its script and input files. The README currently says the mapping is "recorded in the presentation role's repository", which the submission archive does not contain. Also reconcile the file names (fig1/fig3/fig4/fig5, tab1/tab3/tabA1) with the paper's numbering (Fig 1-4, Tab 1-3, A1).

**may**
- m1: Say why a model-agnostic estimator is audited on tree models. Deployers usually run TreeSHAP on XGBoost/RF (log-odds, deterministic). Scope the practical relevance to black-box/LR/MLP and to the probability-scale game.
- m2: Add Slack et al. 2021 (Reliable Post hoc Explanations: Modeling Uncertainty in Explainability, arXiv:2008.05030, which models the uncertainty of sampling-based LIME/SHAP), Štrumbelj and Kononenko (sampling Shapley values) and the shap software itself to the references. The list has about 37 entries; the venue record suggests 35-60.
- m3: Presentation. In Fig 1 the legend mixes panel tags "(a)/(b)" with the series; Fig 3's legend is crowded (the "(c)" legend entries). §5.2 and §5.6 are paragraphs of nearly 30 numbers each, which is hard to read. Move per-cell numbers to the tables and keep one claim per paragraph.
- m4: Put the R=20 optimism (up to +0.07 at δ=0.05) in the Table 1 caption and next to the abstract range 74-94%, not only in Limits and Appendix B. The abstract's "same budget without it is reliable for 87-99%" mixes Kernel without l1 and Covert-Lee arms; name the arm.
- m5: The supplement omits the raw main-grid arrays (90 MB), so Tables 1-2 can be regenerated from the shipped per-instance statistics only. Say in README which files rebuild which table without rerunning the grid.

## Conclusion
Not approved at 92b8ca42184d. Request changes (M1-M4). M1, M2 and M4 are small edits. M3 needs new runs.
