# Prior work and how the study relates to it

Status: entries marked [starter] come from the task's `starter_literature.md`; [found] were located by literature search (title/abstract seen, full text not yet read); [to read] must be read before the paper claims anything about them.

## Benchmark prediction from fewer items (closest methods; to be run as baselines)
- [starter] Vivek et al., Anchor Points, EACL 2024, arXiv:2309.08638 — cluster items by source-model response vectors; weighted-mean estimate. Baseline: anchor-weighted / anchor-predictor.
- [starter] Maia Polo et al., tinyBenchmarks, ICML 2024, arXiv:2402.14992 — anchors + IRT (p-IRT, gp-IRT). Baseline.
- [starter] Kipnis et al., metabench, ICLR 2025, arXiv:2407.12844 — IRT-information selection + GAM. Baseline.
- [starter] Pacchiardi et al., arXiv:2409.03563 — assessor trained on reference-instance outcomes. Baseline (possibly simplified).
- [starter] Li et al., Active Evaluation Acquisition, ICML 2025, arXiv:2410.05952 — learned adaptive item selection. Baseline or documented omission.
- [starter] Zhang, Dorner, Hardt, NeurIPS 2025, arXiv:2506.07673 — starter citation; it is the published paper the task says is already studied: not used as evidence, only cited as related work as the task's own list gives it (the description in the list is all that was used).
- [starter] Balkır et al., arXiv:2601.13885; Ghosh et al., ONEBench arXiv:2412.06745 — adaptive/sparse evaluation; related work.
- [starter] MMLU-Pro (2406.01574), HELM (2211.09110), Open LLM Leaderboard v2 — data provenance.

## Design-based / model-assisted estimation (the method's roots)
- [found] Angelopoulos et al., Prediction-powered inference, Science 2023 (PPI) — [to read; confirm reference].
- [found] Zrnic & Candès, Active Statistical Inference, arXiv:2403.03208 (ICML 2024) — uncertainty-proportional sampling with unbiased correction. Closest method family.
- [found] Robust Sampling for Active Statistical Inference (NeurIPS 2025, doi 10.52202/085713-2312) — mixing uniform sampling to protect against bad uncertainty estimates; motivates our robustified designs.
- [found] Fisch et al., Stratified Prediction-Powered Inference for Hybrid Language Model Evaluation, arXiv:2406.04291.
- [found] Kossen et al., Active Testing: Sample-Efficient Model Evaluation, ICML 2021, arXiv:2103.05331; Sample Efficient Model Evaluation (Poisson / importance sampling), arXiv:2109.12043.
- [found] Active Testing of LLMs via Approximate Neyman Allocation, arXiv:2605.10075 (2026) — Liu, Zhang, Liu, Zhu. Abstract read (OpenAlex): stratifies the evaluation pool with surrogate-model semantic entropy, approximate Neyman allocation, for generative tasks; up to 28% MSE reduction over uniform. Full text not accessible (arXiv blocked from here); relation: same design idea with a live surrogate; ours uses stored binary records of other models and tests under model shift. Soften novelty accordingly.
- [to find] Cochran, Sampling Techniques (stratification, Neyman allocation, FPC); Särndal et al. model-assisted survey sampling (GREG / difference estimators).
- [to find] Psychometric references for IRT with LLM benchmarks as needed.

## Gap the study fills
Source-informed *designs* (inclusion probabilities) with design-unbiased correction, evaluated for cross-model transfer under explicit model-shift regimes with an effective-sample-size metric. Not claimed: that PPI-style estimators are new (they are not; the aipw method exists in the data repository's package), nor that model-based predictors are worse — that is a hypothesis the experiments decide.


## Added for idea-repo#9 (paper-repo, review of paper-repo#5)

- **Perlitz et al., Efficient Benchmarking (of Language Models)** [found; read abstract, intro, checklist, Flash-HELM, conclusion]. Frames the same cost problem on HELM: how much of a benchmark can be dropped before rankings change (DIoR measure); Flash-HELM ranks a new model with a fraction of the examples and refines near the top. It chooses what to evaluate from benchmark design and the new model's own running ranks, not from a source-model response matrix, and it is not an estimator of the full-benchmark score with an error bar. Relation: earlier statement of the problem and a reason to report ranking at the top end; HELM is also one of our two data sources. Related work, not a baseline.
- **Rodriguez et al., Evaluation Examples are not Equally Informative** [found; abstract only]. Bayesian IRT leaderboard (item difficulty, subject skill), used to judge leaderboards, find informative examples and label errors. Relation: origin of the IRT view of item informativeness that pIRT/tinyBenchmarks-style predictors build on; no k-item prediction problem. Cite in one sentence with IRT; not a baseline.
- **Prabhu et al., Efficient Lifelong Model Evaluation (Sort & Search)** [found; abstract, intro, formulation]. Reuses earlier models' results to rank items by difficulty and predict a new model's per-item outcomes from few evaluations; vision benchmarks; the setup is the same shape as ours (source matrix, new model, small subset). Relation: a published baseline already in the study (`sortsearch`), so the baseline description should cite this paper, not only the package.
