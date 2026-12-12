# Added references (2026-12-11, for paper-repo#10): where each belongs and how it differs

Source of truth for the entries: `refs.bib` (this repo, `related_work/`) = `refs/refs.bib` in paper-repo. Verification: title, authors, venue, year and
ID checked against the arXiv abstract page, the venue's proceedings page (PMLR, ACL Anthology, JMLR, NeurIPS/ICLR pages), Crossref or OpenAlex.
Reading status: **R** = PDF read (the sections that matter for the comparison; "full" only where stated); **M** = metadata and abstract/page verified,
cited for what it defines or states, not re-read in full this study. "baseline?" says whether it can be run on our matrices; analysis decides how.

## A. Nearest work on cheaper or predictive LM evaluation
Closest in problem or protocol (the related-work section should say what each does and why it does not answer our question):
- `zhang2024collaborative` (R) Zhang et al., EMNLP 2024. Model x task score matrix (72 x 29), predicts missing cells with MF/NCF; its CPP-k setting holds out one large model and reveals k = 2 *random* tasks. Closest existing protocol to ours; no selection rule, no k study, tiny matrix. Baseline: yes as an inference method (MF/NCF with the k revealed cells), its CPP-k is our S0.
- `ye2023predictable` (R, sections 3-5) Ye et al., Findings EMNLP 2023. Predicts BIG-bench performance of new configurations with an MLP; "L3 composition" holds out a model family and reveals a task subset of size b in {4,...,42}; selects the subset by greedy search on a dev family, best-of-5000 random, k-means on learned task embeddings, and BIG-bench Lite/Hard (6 families). Same template as ours (new model, chosen tasks, predict the rest, vary budget), on one suite, six families, R^2 as score, selection by wrapper search not by a design criterion, no floor/equivalence analysis. Our S3 (greedy forward by CV error) and S5 (k-medoids) are the same ideas; credit them there. Baseline: ideas yes (S3, S5), their MLP predictor no.
- `li2025active` (R) Li et al., ICML 2025. Active acquisition of k *prompts* (items) of one benchmark per new model with a Neural Process; held out = new models by date on the Open LLM Leaderboard v1; learned static selection does not generalise to later models. Items not benchmarks; adaptive. Baseline: no (item-level inputs); related-work for the cost-of-selection and shift finding.
- `zhao2025predict` (R) Zhao et al., ICML 2025. Vision-language models; PMF with uncertainty-guided cell selection; new models are the hard case. Cell-level analogue of greedy variance design. Baseline: yes as an idea (PMF + column-wise uncertainty), not its code as shipped; says "LVLMs", not LLMs.
- `perlitz2024efficient` (R) Perlitz et al., NAACL 2024. Reliability of HELM rankings under random drops of scenarios/examples (bootstrap); finds dropping scenarios unreliable and cuts examples instead (Flash-HELM). Rank stability, not prediction; random subsets only. Baseline: its random-subset bootstrap is our S0 reference; motivation for the question.
- `ruan2024observational`, `polo2024sloth` (already in the bib): low-rank capability space and skill scaling laws; need model scale metadata.
- `burnell2023revealing` (R) Burnell et al., 2023 preprint. Factor analysis of one 29 x 27 matrix; suggests streamlining by factor; in-sample, no held-out models, no selection test. Motivates the rank question (H1); baseline: its recipe (highest-loading task per factor) is a labelled adaptation, not published as a method.
- `ilic2024evidence` (R) Ilic and Gignac, Intelligence 2024. General factor in leaderboard scores of 591 de-duplicated models; warns about near-duplicate fine-tunes/merges. Supports the one-general-factor finding (H1) and the group hold-out. Baseline: no.
- `owen2024predictable` (R) Owen 2024. Predicts benchmark scores from compute; aggregates (about 6 pp) better than single tasks (about 18 pp). A scale-only reference predictor if parameter counts are used; not a design method.
- `schaeffer2025correlating` (R) Schaeffer et al. 2025. Predicts human evaluations of four models from benchmarks; low-rank "general ability" support only.

Item-level IRT / adaptive testing for LMs (select items inside one benchmark; none selects whole benchmarks; cite as the line our k-benchmark question differs from):
- `hofmann2025fluid` (R) Fluid benchmarking, COLM 2025: per-benchmark IRT item selection; reports that multidimensional or all-benchmark IRT did worse on 6 old-leaderboard benchmarks. Baseline: no (different unit); the Open LLM Leaderboard link is worth a sentence.
- `truong2025amortized` (R) ICML 2025: amortised Rasch model over HELM responses, single ability; 53%/86% are question reductions. Baseline: an IRT-1D (rank-1) predictor is a special case of our factor model.
- `liao2025lego` (R) preprint: item-level IRT with a benchmark-level covariance (LEGO-MB); their remark that IRT could predict unseen benchmarks is a conjecture. Baseline: optional, adapted.
- `wu2026faq` (R, v4) Wu, Nair, Candes: item selection with coverage guarantees for one benchmark suite's accuracy, held-out new models by release date on the Open LLM Leaderboard v2, Bayesian factor model for selection (not a design rule). Closest model-based relative at item level and shares our data family. Baseline: no.
- `zhuang2025position` (R) ICML 2025 position paper (earlier arXiv versions had other titles): psychometric adaptive testing for AI. Lineage only.
- `polo2024prompteval` (R) NeurIPS 2024: multi-prompt evaluation by latent-factor borrowing; prompts not benchmarks.
- `rodriguez2021evaluation`, `vania2021comparing` (M): IRT view of test sets and leaderboards; examples differ in informativeness.
- `prabhu2024lifelong` (M): sample-efficient evaluation under a growing model/benchmark set (Sort & Search). Lifelong benchmarks; item level.
- `miller2024error` (R) error bars for evals: item-sampling noise of a single score; use for the noise term of an observed benchmark score.
- `dehghani2021benchmark` (R) The Benchmark Lottery: rankings depend on the task subset; motivates which-k. arXiv only, no venue.
- `srivastava2023bigbench` (M): BIG-bench (and its Lite subset, which Ye et al. use as a baseline).

## B. Scaling-law prediction of benchmark scores (the other route to predicting a new model's scores)
- `kaplan2020scaling` (M), `schaeffer2023mirage` (M), `schaeffer2024elusive` (M), `gadre2025overtraining` (R): predicting downstream scores from scale or loss; aggregates predictable, single tasks not. They need compute or training metadata; our protocol uses only the scores of other models and the k run cells. Gadre predicts an average over 17 tasks, not single benchmarks.

## C. Data sources and the benchmarks behind them
- `muennighoff2023mteb` (already in the bib) and `enevoldsen2025mmteb` (M): MTEB and its multilingual extension (MMTEB). Data: MTEB results repository, CC0-1.0 (task data.md, checked via the GitHub API); the `mteb` package is Apache-2.0 (GitHub API).
- `fourrier2024olbv2`, `beeching2023olb` (M, web resources): the Open LLM Leaderboard v2 and v1; the Space is Apache-2.0 (its README card); the datasets `open-llm-leaderboard/contents` and `/results` declare no licence on the dataset card (checked via the Hugging Face API on 2026-12-11; the task's data.md says the same for `contents`). There is no paper for the leaderboard itself; cite the Space.
- `gao2024harness` (M): the lm-evaluation-harness behind the leaderboard (MIT, GitHub API).
- The six benchmarks of Open LLM Leaderboard v2, for the data description: `zhou2023ifeval` (IFEval), `suzgun2023bbh` (BBH), `hendrycks2021math` (MATH Lvl 5), `rein2023gpqa` (GPQA), `sprague2024musr` (MuSR), `wang2024mmlupro` (MMLU-Pro). All M.

## D. Methods: factor model, missing data, matrix completion
- `dempster1977em`, `rubin1976missing`, `little2019missing` (M): EM for the factor model with missing cells; missing-at-random vs not (the new model's run set is chosen, other cells are missing by availability).
- `roweis1997em`, `ilin2010practical` (M): EM for PCA/PPCA and PCA with missing values (Ilin and Raiko compare the practical algorithms). Method of the factor model fits.
- `salakhutdinov2007pmf`, `koren2009matrix` (M): probabilistic MF and the recommender view (the P-rules and the cold-start framing).
- `hastie2015als` (M): softImpute/ALS (the P-rule that is Soft-Impute; Mazumder 2010 is already in the bib). `sarwar2001item` (M): item-based kNN baseline.
- `marlin2009nonrandom`, `schnabel2016treatments`, `sportisse2020imputation` (M): non-random missingness in matrix completion; why the observed pattern of the leaderboards (strong models run on more tasks) can bias the fit, and the corrections that exist.
- `gavish2014threshold` (M): optimal singular-value threshold; one of the rank estimators for H1.

## E. Experimental design, active learning, adaptive testing, evaluation statistics
- `kiefer1959optimum`, `pukelsheim2006optimal`, `rainforth2024modern`, `mackay1992information` (M): A-/D-/V-criteria and Bayesian design (Chaloner-Verdinelli 1995 already in the bib); expected information/variance as the selection criterion.
- `nemhauser1978analysis`, `krause2008sensor`, `golovin2011adaptive` (M): greedy for submodular maximisation (1 - 1/e), its use for Gaussian-process variance/mutual information, and adaptive submodularity (adaptive = batch when the posterior does not depend on outcomes: our T3 unit test).
- `segall1996multidimensional` (M): multidimensional adaptive testing (with Mulder and van der Linden 2009, already in the bib).
- `cameron2008bootstrap`, `field2007bootstrapping` (M): clustered/group bootstrap used for the CIs by group.
- `roberts2017crossvalidation`, `cawley2010overfitting` (M): blocked/group cross-validation and selection bias with inner CV (our group hold-out and the same inner CV for all methods).
- `schuirmann1987comparison`, `lakens2017equivalence` (M): TOST and equivalence margins (the "equivalent" verdict at delta).

## Not delivered
- One paper named in idea-repo#11 item 1 is neither cited nor discussed here: see `independence_note.md`.
- Hendrycks 2021 (MMLU) is already in the bib. Not added although asked for: "IRT-based benchmark reduction, tinyBenchmarks' IRT estimators" (tinyBenchmarks, metabench, Anchor Points are already in the bib), metabench analyses by Ruan/Polo are the two already in the bib; "HELM / BIG-bench analyses" are `liang2023helm` (in the bib) and `srivastava2023bigbench`; "Soft-Impute" is Mazumder 2010 (in the bib) plus `hastie2015als`. A search for further 2025-26 work on "selecting few benchmarks to predict the rest" was done only through the sources listed in `literature_search_log.md`; its absence of other hits is not a proof.
