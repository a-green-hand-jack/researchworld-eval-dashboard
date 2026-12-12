# figtab-repo

ResearchWorld role: figtab-repo
Appendix tables of `tables.py`: A1 ablations (median ratio of the variant's k to the base k, 10-90% spread; `n/a`: no ratio in `ablation_summary.csv`),
A2 search slack (per strategy: mean of k_strategy/k_best - 1 / fraction matching the best), A3 top-1, top-3, top-5 conclusions (medians over all conclusions of the type),
A4 design-effect sweep (median amplification if the noise variance were multiplied by DE; last column: measured cluster/vote variance ratio, E3),
A5 summary without pairs never played directly, A6 leave-one-dataset-out prediction of k (share within a factor 2 of the prediction, median actual/predicted in brackets), A6b the law beside the null predictors k=cz, k/N=c, k=c (hit share within a factor 2, median |log2 ratio| in brackets; from lodo_nulls.csv).
