# Related work and how the study relates to it

Status: only entries marked *read* have been checked in this turn through the literature search (title/abstract); the rest come from `starter_literature.md` and must be read by whoever cites them before the paper claims anything about their content.

Starter list (objective): PPI (Angelopoulos, Bates, Fannjiang, Jordan, Zrnic, Science 2023, arXiv:2301.09633); PPI++ (Angelopoulos, Duchi, Zrnic, arXiv:2311.01453); Cross-PPI (Zrnic, Candès, arXiv:2309.16598); Active statistical inference (Zrnic, Candès, arXiv:2403.03208); Stratified PPI (Fisch et al., arXiv:2406.04291); DML (Chernozhukov et al., arXiv:1608.00060); folktables (Ding, Hardt, Miller, Schmidt, NeurIPS 2021); Galaxy Zoo 2 (Willett et al.); Wine quality (Cortez et al. 2009).

Additional works found (title/abstract *read*):
- Zhang, Brown, Cai. Semi-supervised inference: General theory and estimation of means. Ann. Statist. 2019, doi:10.1214/18-AOS1756. Efficient mean estimation with labeled + unlabeled covariates; the closest classical theory (efficiency bound, linear-basis estimators). Relation: our efficient-estimator variance and the "which part is reducible" decomposition are in this lineage; novelty is not the estimator but the fixed-predictor, PPI-benchmark audit, the explicit gap to PPI++, and the conditions of no gain.
- Chakrabortty, Cai. Efficient and adaptive linear regression in semi-supervised settings. Ann. Statist. 2018, doi:10.1214/17-AOS1594. Semi-supervised regression coefficient; basis for our secondary target.
- Breidt, Opsomer. Local polynomial regression estimators in survey sampling. Ann. Statist. 2000, doi:10.1214/aos/1015956706. Model-assisted calibration with nonparametric g; the survey-sampling counterpart of recalibration.
- Semi-supervised quantile estimation (arXiv:2201.10208): relevant only if the study extends to quantiles.

- Robins, Rotnitzky, Zhao. Estimation of regression coefficients when some regressors are not always observed. JASA 1994, doi:10.1080/01621459.1994.10476818 (title/abstract *read*). IPW/augmented estimators under missing data, the classical source of the efficient estimator and bound used here.
- Gronsbell, Liu, Tian, Cai. Efficient evaluation of prediction rules in semi-supervised settings under stratified sampling. JRSSB 2022, doi:10.1111/rssb.12502 (title/abstract *read*): semi-supervised evaluation with stratification; related to stratified PPI.

To read/verify before citing (not yet checked): Bickel et al. (semiparametric efficiency); Särndal et al. on GREG; Miao et al. on assumption-lean post-prediction inference. Only cite after checking.

Relation to Cross-PPI: a cross-fitted learner of E[Y|X,f(X)] from the labeled rows, plugged as mean_unl ĝ + mean_lab(Y−ĝ), is the Cross-PPI construction with f untouched. The study's estimator differs by pooling the labeled covariate rows (or λ-scaling), which matters when N is not much larger than n; this is run side by side.

Relation in one line: PPI/PPI++ give the practical family; semi-supervised/AIPW theory gives the efficiency floor; this study measures the gap between them on PPI's own benchmarks at fixed inputs, tests whether a cross-fitted recalibration closes it with valid coverage, and states when it cannot.
