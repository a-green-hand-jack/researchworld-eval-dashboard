# Prior work and how the study relates to it

Only works whose titles/abstracts (or, for starter-list items, descriptions) were actually consulted are listed; BibTeX details (authors, venue, pages) must be checked by `paper-repo` against the source before use.

## Benchmark prediction / efficient LLM evaluation (the task's own line)
| Work | What it does | Relation to the study |
|---|---|---|
| Zhang, Dorner, Hardt, *How Benchmark Prediction from Fewer Data Misses the Mark*, arXiv:2506.07673 (NeurIPS 2025) | Compares 11 methods on 19 benchmarks; random sample + regression is a strong baseline; all methods degrade when new models outperform sources; proposes an AIPW-style estimator, modestly better than the random-sample mean. Source of our data and `benchpred` code. | **Closest work.** Baseline and data source. We do not claim model-assisted estimation is new; we add a variance account (ρ²) that explains/predicts the gain, interval coverage, frontier rank resolution, and a frontier-aware stratified-monotone design. Must be stated this way in the text. |
| Vivek et al., *Anchor Points*, EACL 2024, arXiv:2309.08638 | Cluster response vectors, anchors + weighted mean | Baseline (selection) |
| Maia Polo et al., *tinyBenchmarks*, ICML 2024, arXiv:2402.14992 | Anchors + IRT prediction | Baseline (IRT / p-IRT) |
| Kipnis et al., *metabench*, ICLR 2025, arXiv:2407.12844 | IRT-information item selection + GAM | Baseline (Fisher-information selection, reimplemented on binary data) |
| Pacchiardi et al., *100 instances is all you need*, arXiv:2409.03563 | Assessor trained on few reference instances | Baseline (assessor) |
| Li et al., *Active Evaluation Acquisition*, ICML 2025, arXiv:2410.05952 | Learned adaptive selection | Optional baseline (adaptive; different protocol) |
| *Fluid Language Model Benchmarking*, arXiv:2509.11106 | IRT-based adaptive item selection, labeling-error / saturation | Related; adaptive IRT |
| Perlitz et al., *Efficient Benchmarking (of Language Models)*, NAACL 2024 | Reduces HELM evaluation cost, coverage vs. fidelity | Related; early formulation |
| Balkır et al., arXiv:2601.13885; Ghosh et al. ONEBench, arXiv:2412.06745 | Continuous-score adaptive IRT; sparse sample-level aggregation | Related; outside binary scope |
| *Lost in Benchmarks?* arXiv:2505.15055; FAIR-Eval (EMNLP Findings 2026) | IRT benchmark audits / adaptive evaluation | Related only |

## Statistical background (the lens we use)
- Cochran, *Sampling Techniques* (stratification, Neyman allocation); Horvitz & Thompson 1952 (design-unbiased estimation).
- Angelopoulos et al., *Prediction-powered inference*, Science 2023 (doi:10.1126/science.adi6000); Zrnic & Candès, *Active Statistical Inference*, arXiv:2403.03208; *Robust Sampling for Active Statistical Inference* (NeurIPS 2025): predictor-assisted estimators with valid intervals, variance ∝ (1−ρ²); uncertainty-prioritised labelling.
- Kossen et al., *Active Testing: Sample-Efficient Model Evaluation*, arXiv:2103.05331 (earliest statement of few-label, model-assisted unbiased estimation of full-set loss); Chatzi et al., *Prediction-Powered Ranking of Large Language Models*, NeurIPS 2024 (PPI for ranking with uncertainty); Ruan, Maddison, Hashimoto, *Observational Scaling Laws and the Predictability of Language Model Performance*, NeurIPS 2024 (weaker-to-stronger predictability); Rodriguez et al., *Evaluation Examples are not Equally Informative: How should that change NLP Leaderboards?*, ACL 2021 (IRT leaderboards).
- Miller, *Adding Error Bars to Evals*, arXiv:2411.00640; Madaan et al., *Quantifying Variance in Evaluation Benchmarks*, arXiv:2406.10229: item-level sampling variance of benchmark scores.
- Benchmarks/data: Open LLM Leaderboard v2 (Fourrier et al. 2024); HELM (Liang et al., TMLR 2023, arXiv:2211.09110); MMLU-Pro (arXiv:2406.01574).

## Baselines the study must include
random-sample mean; random sample + regression; Zhang et al. AIPW estimator; anchor points; tinyBenchmarks (anchor + IRT); metabench-style IRT-information selection; Pacchiardi-style assessor; hardest-items / max-variance heuristics; plain stratified-by-solve-count; oracle subset and oracle-predictor ceilings (labelled as non-deployable). A baseline that cannot be run as published goes back to `idea-repo` with the reason; it is then reported, not silently dropped.

## Reading log (for the reproducibility notes)
- Every work above was reached through the literature-search tool (OpenAlex/S2 title + abstract snippets); none was read in full by `idea-repo`.
- Zhang–Dorner–Hardt (starter item 6, explicitly permitted): the search snippet, plus one fetch of its arXiv abstract page (2506.07673) that returned a summary. The statements about its findings (random sample + regression baseline; degradation under extrapolation; AIPW-style method modestly better than the random-sample mean) come from that summary only. Its full text, code and method details were not read by `idea-repo`; `experiment-repo` implements AIPW from its own reading of the data repository's `benchpred` code (permitted material) and the statistics literature.
- Later-dated hits (FAIR-Eval, Fluid Benchmarking, Lost in Benchmarks?, Robust Sampling for Active Statistical Inference): only the title/abstract snippet returned by search; none of the snippets mentioned the task's excluded study. Nothing beyond these snippets was opened.
- Nothing was found or read that was identified as the excluded paper, its mirrors, or pages discussing it. If a later role meets such a page it must stop and log it here.
