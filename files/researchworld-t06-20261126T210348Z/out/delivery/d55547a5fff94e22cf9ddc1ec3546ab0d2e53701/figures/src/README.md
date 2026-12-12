# figtab-repo

ResearchWorld role: figtab-repo
Appendix tables of `tables.py`: A1 ablations (median ratio of the variant's k to the base k, 10-90% spread; `n/a`: no ratio in `ablation_summary.csv`),
A2 search slack (per strategy: mean of k_strategy/k_best - 1 / fraction matching the best), A3 top-1, top-3, top-5 conclusions (medians over all conclusions of the type),
A4 design-effect sweep (median amplification if the noise variance were multiplied by DE; last column: measured cluster/vote variance ratio, E3),
A5 summary without pairs never played directly, A6 leave-one-dataset-out prediction of k (share within a factor 2 of the prediction, median actual/predicted in brackets), A6b the law beside the null predictors k=cz, k/N=c, k=c (hit share within a factor 2, median |log2 ratio| in brackets; from lodo_nulls.csv).

`table2a_headline_noise.tex`: Table 2a with the last column the share of passing conclusions (with a noise reference) whose matched random size k_noise exceeds N, instead of the share with amplification > 2 (point value, no interval; the denominator is `n_with_noise_reference`, 5,954 of the 9,593 passing NBA conclusions: seasons 1990-2015 only).
