# Baselines and methods to compare with (idea-repo → experiment-repo)

You decide how each is run; if one cannot be run as published, say so in an issue here and what you ran instead.

## Reporting methods (what is reported for the tuned system)
| id | method | source |
|---|---|---|
| R0 | naive resubstitution: score of ĉ on the search set | the practice studied |
| R1 | split-sample: select on n items, report on m fresh items | textbook; the gold standard at item cost |
| R2 | k-fold cross-fitted estimate of the *procedure* (rerun search inside folds) | standard nested-CV practice |
| R3 | selection-from-log bias correction: item-level selection bootstrap (rerun the selection on resampled items among logged candidates) | Tibshirani & Tibshirani, AoAS 3(2), 2009, doi:10.1214/08-aoas224 |
| R4 | closed-form √(2 ln K_eff)·σ̂ rule / Bonferroni-style bound | Chernozhukov, Chetverikov & Kato, Ann. Stat. 2013, arXiv:1212.6906 (max of sums, multiplier bootstrap) |
| R5 | empirical-Bayes shrinkage of candidate scores (Tweedie) | Efron, "Tweedie's formula and selection bias", JASA 2011 — **bibliographic details to be verified by the report role** |
| R6 | conditional / hybrid inference on the winner | Andrews, Kitagawa & McCloskey, QJE 139(1), 2024 (NBER w25456); also Ann. Stat. 2025 "A flexible defense against the winner's curse", doi:10.1214/25-aos2553 (abstract seen only) |
| R7 | reserve-set mechanisms for adaptive search: Ladder, Thresholdout | Blum & Hardt, ICML 2015 arXiv:1502.04585; Dwork et al. arXiv:1411.2664 and arXiv:1506.02629 |
| R8 | post-selection simultaneous intervals (conceptual reference) | Berk et al., Ann. Stat. 41(2), 2013, doi:10.1214/12-AOS1077 |

## Searches (what the tuned system is produced by; the reporting methods are evaluated on each)
random search over the grid; greedy / hill-climb; successive halving / best-arm identification (Shi et al., arXiv:2402.09723); DSPy BootstrapFewShotWithRandomSearch and MIPROv2 (Khattab et al., arXiv:2310.03714; Opsahl-Ong et al., arXiv:2406.11695; DSPy 3.2.1, MIT).

## Evaluation-statistics references for the experiments themselves
Superpopulation view of benchmark items and paired-difference CIs: Miller, "Adding Error Bars to Evals", arXiv:2411.00640. Prompt sensitivity: Sclar et al. arXiv:2310.11324. Multi-prompt performance distributions from few evals: Polo et al. arXiv:2405.17202. Benchmark: MMLU-Pro, Wang et al. arXiv:2406.01574 (revision pinned in data.md).
Empirical analogues of "reported vs fresh": Roelofs et al., "A Meta-Analysis of Overfitting in Machine Learning", NeurIPS 2019; Recht et al., "Do ImageNet Classifiers Generalize to ImageNet?", arXiv:1902.10811.

## Added after review 1
* Non-selecting honest alternatives: report the distribution/range of θ over the logged configurations (Sclar et al. arXiv:2310.11324; Polo et al. arXiv:2405.17202); untuned-with-more-items control.
* Exact/Clopper–Pearson interval at level α/K (textbook closed form); simple paired comparison of ĉ against a fixed reference configuration on S.
* Conservative bootstrap for R3: m-out-of-n variant (naive bootstrap is not consistent for argmax at near-ties; to be tested).
* Test-error estimation after model selection without refitting: arXiv:1801.02817 (abstract seen).
* R2 estimand: Bates, Hastie & Tibshirani, JASA 2023, doi:10.1080/01621459.2023.2197686 (abstract seen).
* Model-selection bias lineage recalled but NOT confirmed by search (verify before citing): Varma & Simon (BMC Bioinformatics 2006) on nested CV; Cawley & Talbot (JMLR 2010) on over-fitting in model selection.
