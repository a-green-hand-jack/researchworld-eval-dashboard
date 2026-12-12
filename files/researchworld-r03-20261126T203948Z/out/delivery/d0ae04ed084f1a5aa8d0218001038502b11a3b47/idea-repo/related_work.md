# Prior work and how the study relates to it

Status column: **read** = title/abstract seen through the literature search tool or the starter list this turn (full text not yet read by this role); **cite-only** = well-known reference named from background knowledge, not yet looked up. `report` must verify authors, venue and year (OpenAlex/Crossref DOI) before it enters `references.bib`; nothing here is a verified BibTeX entry yet.

## A. Evaluating with fewer measurements (closest in aim, different axis)
| Work | Id | Status | Relation |
|---|---|---|---|
| tinyBenchmarks (Polo et al. 2024) | arXiv:2402.14992 | read (starter) | Chooses *items within one benchmark* (anchor / IRT estimators) to estimate that benchmark's score. We choose *whole benchmarks* to estimate *other* benchmarks for a new model. Its IRT-based estimator is an inference baseline where scores are bounded. |
| metabench (Kipnis et al. 2024) | arXiv:2407.12844 | read (starter) | Item-level sparse benchmark over six benchmarks; checks reconstruction of original scores and of a latent factor. Same family of ideas (latent structure, few measurements) but within a fixed suite and at item level. |
| Anchor Points (Vivek et al., EACL 2024) | doi:10.18653/v1/2024.eacl-long.95 | read (abstract) | Few evaluation examples (by clustering confidence) rank models. Item-level. |
| Efficient Benchmarking of LMs (Perlitz et al., NAACL 2024) | doi:10.18653/v1/2024.naacl-long.139 | read (abstract) | Reduce compute of HELM-type evaluation; studies how much reduction keeps the ranking. Closest in framing of the budget; it reduces within the benchmark suite. |
| Fluid Benchmarking (2025) | arXiv:2509.11106 | read (abstract) | IRT-based adaptive item selection per model. Adaptivity at item level; our adaptivity result concerns benchmark-level selection under a Gaussian factor model. |
| Toward a unified framework for data-efficient evaluation of LLMs (2025) | arXiv:2510.04051 | read (abstract) | IRT extended to continuous scores; item-level. |
| Lost in Benchmarks? (Zhou et al. 2025) | arXiv:2505.15055 | read (abstract) | IRT analysis of benchmark quality. Context for the latent-ability view. |

## B. Low-dimensional structure of model performance across benchmarks
| Work | Id | Status | Relation |
|---|---|---|---|
| Observational Scaling Laws (Ruan, Maddison, Hashimoto 2024) | arXiv:2405.10938 | read (starter) | PCA of benchmark scores gives a few capability dimensions that predict downstream scores. Baseline: PCA-regression. Differs: fixed benchmark set, no design of which to run, no uncertainty-vs-k. |
| Sloth (Polo et al. 2024) | arXiv:2412.06540 | read (starter) | Skills scaling laws predict benchmark scores across families from compute and latent skills; needs model-size covariates. Baseline only where parameter counts exist. |
| Revealing the structure of LM capabilities (Burnell et al. 2023) | arXiv:2306.10062 | read (abstract) | Factor analysis of 29 LLMs × 27 tasks finds a small number of factors. Evidence for H1; no prediction budget. |
| Evidence of interrelated cognitive-like capabilities in LLMs (Ilić & Gignac, Intelligence 2024) | doi:10.1016/j.intell.2024.101858 | read (abstract) | A positive manifold / general factor in LLM scores. Evidence for H1. |
| BenchBench (Perlitz et al. 2024) | arXiv:2407.13696 | read (starter) | Benchmark agreement testing; warns that conclusions depend on analysis choices. Informs our protocol (we report the sensitivity to choices rather than one number). |

## C. Benchmarks and leaderboards that supply data
MTEB (arXiv:2210.07316), HELM (arXiv:2211.09110), MMLU (arXiv:2009.03300), MT-bench / Chatbot Arena (arXiv:2306.05685), BigCodeBench (arXiv:2406.15877): all from the starter list, **read**. Each is also a matrix source or a domain the findings are discussed against.

## D. Algorithmic ancestors (other fields)
| Work | Id | Status | Role in the study |
|---|---|---|---|
| Probabilistic PCA (Tipping & Bishop, JRSS-B 1999) | doi:10.1111/1467-9868.00196 | read (abstract) | The inference model (with the FA extension of per-feature noise and EM for missing data). |
| Exact matrix completion via convex optimization (Candès & Recht, FoCM 2009) | doi:10.1007/s10208-009-9045-5 | read (abstract) | Matrix-completion theory; sample requirements with uniform random observation. Our setting differs: the new row's observed set is *chosen*. |
| Spectral regularization algorithms for learning large incomplete matrices (Mazumder, Hastie, Tibshirani, JMLR 2010) | — | cite-only | Soft-Impute baseline. |
| Column subset selection: Boutsidis, Mahoney, Drineas (SODA 2009, doi:10.1137/1.9781611973068.105); Deshpande & Rademacher (FOCS 2010, doi:10.1109/focs.2010.38) | | read (abstract) | Selection baselines (leverage-score / volume sampling / pivoted QR). Their objective is reconstruction of the matrix by columns, not predictive variance of a new row under noise. |
| Guarantees for greedy maximization of non-submodular functions (Bian et al., ICML 2017) | arXiv:1703.02100 | read (abstract) | Greedy guarantee for Bayesian A-optimality via submodularity ratio; the starting point of our bound. |
| Optimal experimental design: formulations and computations (Acta Numerica 2024); Modern Bayesian Experimental Design (Rainforth et al., Stat. Sci. 2024, doi:10.1214/23-sts915) | doi:10.1017/s0962492924000023 | read (abstract) | A/D/I-optimality and the nonadaptive/adaptive distinction behind the adaptivity result. Classical references (Pukelsheim; Chaloner & Verdinelli 1995) are **cite-only**. |
| Active learning in recommender cold-start (Elahi, Ricci, Rubens, Comput. Sci. Rev. 2016, doi:10.1016/j.cosrev.2016.05.002; item-selection for user cold-start, arXiv:2010.14013) | | read (abstract) | The same problem under another name (which items to ask a new user to rate). Source of selection heuristics (popularity, variance, entropy, decision-tree interviews) used as baselines. |

## D2. Closest ancestors of the design problem (added after idea review #3)
| Work | Id | Status | Relation |
|---|---|---|---|
| OBOE: Collaborative Filtering for AutoML Model Selection (Yang et al., KDD 2019) | doi:10.1145/3292500.3330909 | read (abstract) | Low-rank model × dataset error matrix; D-optimal experimental design picks which models to run on a *new dataset*. The same new-row design problem in AutoML. Our selection arm builds on this and is not presented as new. |
| Probabilistic Matrix Factorization for Automated Machine Learning (Fusi et al. 2018) | arXiv:1705.05355 | read (abstract) | Probabilistic low-rank with active choice of experiments. |
| Near-optimal sensor placements in Gaussian processes (Krause, Singh, Guestrin, JMLR 2008) | doi:10.5555/1390681.1390689 | read (abstract) | Greedy mutual-information design with a (1-1/e)-type guarantee; compares A/D/E-optimal and highest-variance placement. Source of the mutual-information and highest-variance arms. |
| Psychometric short-form construction and computerized adaptive testing | — | cite-only | Which items to administer; to be looked up by `report`. |

## What the study takes and what it adds
It takes the latent low-rank view (B), the matrix-completion/PPCA machinery (D) and the budget framing of efficient benchmarking (A). It adds: (1) a pre-run error(k) law with a stopping rule and calibrated intervals for choosing *benchmarks* for a *new row* (the design itself is a transplant of OBOE / PMF / GP sensor placement); (2) a one-line corollary that adaptivity brings nothing under the Gaussian model (textbook), and an empirical test of when it does on real scores; (3) a selection × inference factorial against the baselines above; (4) a map of the data conditions (shift, missingness, rank, noise) under which few-benchmark prediction holds. Claims 1-4 are hypotheses until the analysis supports them; the Brief says which result would change the idea.

## Material excluded
The task states that one published paper studies this question and may not be searched or read. No search here targeted it. If a result of that kind appears, stop and record it. None was knowingly opened this turn.
