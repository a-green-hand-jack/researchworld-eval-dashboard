# Prior work and how the study relates to it

Status of each source: "starter" = from the task's `starter_literature.md`; "found" = title/abstract seen in a literature search by this role. Details beyond the abstract (exact estimator forms, assumptions) must be checked against the paper by whoever writes them into the text; nothing here is quoted from a full read.

## Prediction-powered inference (the methods to be compared with)
- Angelopoulos, Bates, Fannjiang, Jordan, Zrnic. Prediction-Powered Inference. Science 2023, arXiv:2301.09633 (starter). Linear-free control variate with fixed weight 1: mean_lab(Y - f) + mean_unl(f); CLT intervals. Baseline "PPI".
- Angelopoulos, Duchi, Zrnic. PPI++. arXiv:2311.01453 (starter). Power-tuned weight λ; also quantiles, OLS/GLM. Strongest published fixed-predictor baseline: "PPI++". Reference implementation `ppi-python==0.2.3`.
- Fisch et al. Stratified PPI. arXiv:2406.04291 (starter). Stratifies by predictor value; designed for hybrid LM evaluation with stratified labeling. Closest in spirit to binned recalibration; the study's post-stratified estimator is the i.i.d.-label version and is compared with it.
- Zrnic, Candès. Cross-PPI, arXiv:2309.16598 (starter): predictor trained on the same labels. Not applicable here (predictor fixed); cross-fitting of the *calibrator* in our estimator is a different object.
- Zrnic, Candès. Active Statistical Inference, arXiv:2403.03208 (starter): chooses which points to label. Excluded by the fixed-labels constraint; related as another route to narrower intervals.

## Efficiency theory the study builds on
- Chernozhukov et al. Double/Debiased ML, arXiv:1608.00060 (starter): cross-fitting, Neyman-orthogonal scores; validity with estimated nuisance. Our estimator is the AIPW/DML estimator for a mean under MCAR labeling with nuisance m(S)=E[Y|S].
- Zhang, Brown, Cai. Semi-supervised inference: general theory and estimation of means. Ann. Statist. 2019, doi:10.1214/18-aos1756 (found). Efficiency for the mean with unlabeled covariates; assumption-lean.
- Chakrabortty, Cai. Efficient and adaptive linear regression in semi-supervised settings. Ann. Statist. 2018, doi:10.1214/17-aos1594 (found). Semi-supervised OLS (basis for the regression extension).
- Chakrabortty, Dai, Carroll. Semi-Supervised Quantile Estimation: Robust and Efficient Inference in High Dimensional Settings. arXiv:2201.10208 (abstract page read). Imputation inside the quantile estimating equation plus a debiasing step: root-n consistent and asymptotically normal for any imputation model, more efficient than the supervised sample quantile, semiparametrically optimal when the imputation model is correct. This is the closest prior work for the quantile estimand; the claim "same estimator class" is theirs. Variance formula and assumptions not read; do not state them.
- Chakrabortty, Cai 2018 (above): abstract seen only (OLS under a small labeled / large unlabeled sample; the full abstract could not be fetched). Cite for semi-supervised OLS, not for specific results.
- Other found, unread (cite only after reading): semi-supervised linear regression (doi:10.1080/01621459.2021.1915320), high-dimensional optimal and safe semi-supervised estimation (doi:10.1080/01621459.2023.2277409).

- Miao, Miao, Wu, Zhao, Lu. Assumption-lean and data-adaptive post-prediction inference (POP-Inf). arXiv:2311.14220 (found, abstract only; CRAN package popinf). PPI-family estimator with data-adaptive correction: bears on novelty of the estimator, so the study does not claim the estimator as its novelty.
- Prediction de-correlated inference (PDC). Austral. N. Z. J. Stat. 2024, doi:10.1111/anzs.12429 (found, abstract only). Same remark.

## Data
- ppi-python v0.2.3 example data (task `data.md`); Ding et al. folktables/ACS (starter); Galaxy Zoo 2, Willett et al. (starter, origin of `galaxies`); Cortez et al. wine (starter, optional, no predictions).

## Relation / gap
(Revised after idea review round 1.) The estimator (cross-fitted AIPW on f) is not claimed as new; it is the semi-supervised/DML estimator, and PPI-family adaptive estimators exist. The claimed gap is the quantified headroom of PPI++ in the fixed setting, the finite-n crossover, the diagnostic and the matched-coverage interval comparison.

PPI and PPI++ use a one-parameter linear correction (pooling labeled features into the average is only a reparametrisation of the weight and is not a source of headroom). The semi-supervised estimation literature gives the efficiency bound in general, but does not (to this role's search) quantify the headroom of PPI++ on the standard PPI datasets, as a function of n and N/n, nor give a label-only diagnostic for when recalibration helps. The study supplies that, plus the valid-but-no-gain and invalid (shift) cases. Not searched, by task rule: the single published paper the task reserves.
