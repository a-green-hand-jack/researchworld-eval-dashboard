# Prior work the study relates to (metadata checked against arXiv/OpenAlex; only entries below were looked up)

Method families the study must compare with (all supplied in the task's starter list; implementations to be checked by `experiment-repo` against the paper and against the supplied `benchpred` package):
- Anchor Points - Vivek, Ethayarajh, Yang, Kiela, EACL 2024, arXiv:2309.08638. Cluster items by source-model response vectors; weighted anchors.
- tinyBenchmarks - Maia Polo et al., ICML 2024, arXiv:2402.14992. Anchors + IRT ("p-IRT/gp-IRT" style correction).
- metabench - Kipnis et al., ICLR 2025, arXiv:2407.12844. IRT-information item selection + GAM prediction.
- Pacchiardi, Cheke, Hernandez-Orallo, arXiv:2409.03563. Assessor trained on source models' results from reference items.
- Active Evaluation Acquisition - Li et al., ICML 2025, arXiv:2410.05952. Learned adaptive selection; needs training of a policy (CPU-heavy; include only if budget allows, state if not run).
- Zhang, Dorner, Hardt, NeurIPS 2025, arXiv:2506.07673 (starter list item 6): supplies the data and the `benchpred` implementations; treat the implementations as baselines to inspect, not as ground truth.
- Balkir et al., arXiv:2601.13885 (continuous scores; out of scope for binary data, cite as related adaptive testing).
- ONEBench (Ghosh et al., arXiv:2412.06745): sparse-measurement aggregation; related, not a baseline.

Closest work from the statistics-of-evaluation side, found by us (abstract level; cite with care and position against):
- Wu, Nair, Candes (the 'factorized active querying' (FAQ) method is this paper), "Efficient Evaluation of LLM Performance with Statistical Guarantees", arXiv:2601.20251 (2026-01-28). Finite-population inference, Bayesian factor model on history, adaptive sampling with CIs. Closest to our estimation view; differs in that it targets confidence intervals for given models, whereas we target selection+point prediction/ranking under leave-target-out including extrapolation, and compare components. Use at abstract level only (the objective forbids pages that discuss the specific published work; we cannot tell which later pages do). If a page discusses it, stop reading and record where/how much in the reproduction notes.
- Fisch et al., "Stratified Prediction-Powered Inference for Hybrid Language Model Evaluation", arXiv:2406.04291 (2024). Stratified PPI for LLM evaluation with auto-rater predictions.
- Angelopoulos, Bates, Fannjiang, Jordan, Zrnic, "Prediction-powered inference", Science 2023, doi:10.1126/science.adi6000.
- Breidt and Opsomer, "Model-assisted survey estimation with modern prediction techniques", Statistical Science 2017, doi:10.1214/16-sts589. Survey-sampling roots (difference/GREG estimators; Cassel, Sarndal, Wretman 1976 is the original difference estimator, cited from the secondary source only - verified via Crossref: Biometrika 63(3):615-620, 1976).
- Zrnic and Candes, "Active Statistical Inference", arXiv:2403.03208 (2024; abstract level): label where a model is uncertain under a budget, rely on predictions elsewhere, inference stays valid. Closest statistical relative of SADE's variance-aware inclusion probabilities plus difference estimator; cite and credit it, claim no novelty for that mechanism.
- Kossen et al., "Active Testing", arXiv:2103.05331 (2021; abstract level): select test points to label for sample-efficient evaluation.
- Angelopoulos et al., "PPI++", arXiv:2311.01453 (abstract level): power-tuned PPI (the shrinkage weight w in SADE plays the same role).
- Further checked sources (survey sampling, IRT, efficient evaluation, protocol methods, benchmark sets): see `refs/README.md` in `paper-repo`.
- Hofmann et al. (abstract level only), "Fluid Language Model Benchmarking", arXiv:2509.11106: IRT-based item selection for efficiency/validity; related adaptive evaluation.
- Holistic Evaluation of Language Models (Liang et al., arXiv:2211.09110) and Open LLM Leaderboard v2: data origins.

Open gaps the study addresses: component-wise comparison under identical leave-target-out protocol; extrapolation and few-source regimes; effective-sample-size unit; negative-result diagnosis.
- van der Laan, Polley & Hubbard (2007), *Super Learner*, Stat. Appl. Genet. Mol. Biol. 6(1), doi:10.2202/1544-6115.1309 (Crossref metadata checked; full text not read). ADAPT is cross-validated estimator selection in this style; what is specific here is a sources-only, leave-one-family-out, nested choice among SRS_DIFF, SADE and BESTK for one benchmark/split/S/k.
