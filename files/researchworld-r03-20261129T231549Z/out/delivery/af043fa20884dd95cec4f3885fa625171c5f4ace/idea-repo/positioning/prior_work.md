# Prior work and how the study relates to it

Status of reading: sources were first found by title/abstract; the report role then opened them (see issue #5) and its verified bibliography is now `references.bib` here (copied from `paper-repo` dev). Elahi+16 (survey), Nemhauser+78 and Lei+18 were seen as metadata only: only the textbook statements are made about them. Venues: tinyBenchmarks ICML 2024; metabench ICLR 2025; Fluid benchmarking COLM 2025; Yauney+ ICLR 2026; Sloth NeurIPS 2025; Ruan+ NeurIPS 2024; MTEB EACL 2023; HELM TMLR 2023. Bibliographic data are in
`references.bib`. Nothing below was taken from the paper the task reserves.

## Lines of work and what each leaves open

| Line | Sources | What it does | What it leaves open for this study |
|---|---|---|---|
| Fewer *items* inside one benchmark | tinyBenchmarks (Polo+24), Anchor Points (Vivek+24), metabench (Kipnis+24), Efficient Benchmarking (Perlitz+24; item side), Fluid benchmarking (Hofmann+25), micro-benchmark reliability (Yauney+25) | Shrinks one benchmark's item set; estimates that benchmark's score (metabench also reconstructs six benchmarks jointly from a sparse item set). | The unit of cost here is a whole benchmark; the target is the *other* benchmarks' scores. Item-level data is not what leaderboards publish (they publish one score per cell). |
| Cross-benchmark agreement and dropping whole benchmarks | BenchBench (Perlitz+24b), Efficient Benchmarking (Perlitz+24: also drops whole HELM scenarios and finds this hurts ranking reliability far more than dropping items), MTEB/HELM papers | Quantifies how benchmarks agree (rank correlation), how method choices change that, and what is lost when scenarios are dropped. | Agreement is descriptive; it does not say which k benchmarks, how to infer the rest, or how many are enough. |
| Low-dimensional predictors of model performance (closest prior work) | Observational scaling laws (Ruan+24), Sloth (Polo+24b) | Ruan+24 predicts other benchmarks from the model's own scores on a *fixed standard set* of benchmarks (PCA capability measures; compute links models only within a family). Sloth fits skill scaling laws across families on Open LLM Leaderboard benchmarks. | The predictor benchmarks are fixed in advance: no choice of *which* benchmarks to run, no count of *how many* suffice, no selection-aware uncertainty or stopping rule, no floor/spectrum analysis of error versus k. |
| Cold-start elicitation in recommenders | Golbandi+11, survey Elahi+16 | Choose which items a new user rates (decision-tree / variance heuristics). | Closest in structure (new row, few chosen columns). Not tuned to leaderboards: dense low-rank score structure, scale heterogeneity, model-family/time shift, no measure of the achievable floor. Source of baselines. |
| Sensor placement / experimental design | Krause+05/08, Das-Kempe 11, Khanna+17 | Greedy selection of k observations in a Gaussian model; (1-1/e) guarantees for mutual information, submodularity-ratio guarantees for variance reduction. | Provides the machinery; not applied to leaderboards, and not paired with the error-vs-k floor analysis and the stopping rule asked for here. |
| Matrix completion / low-rank imputation | Candes-Recht 09, PPCA (Tipping-Bishop 99), column subset selection / ridge leverage scores (Cohen+17) | Recover missing entries from random observed entries; pick representative columns. | Random-entry assumptions are wrong for a *chosen*, *budgeted* column set in a *new* row with MNAR history. |

## Statement of the contribution relative to the above

The closest prior work is Ruan+24: it predicts the rest of the benchmarks from a *fixed* set of observed ones. What it leaves open, and what this study answers, is which k to run, how many are enough, and how uncertain the inference is given that choice. (1) Posing cold-start benchmark selection as Bayesian experimental design on a latent-factor model of
the leaderboard matrix, with a protocol that is leakage-safe, respects the test model's availability
of benchmarks, and tests random / temporal / family shift. (2) Closed forms for greedy selection,
the prediction error, its irreducible floor and a stopping rule for k; a proof that adaptivity cannot
help in the Gaussian model and an empirical test of whether it helps on real data. (3) The first-order
answer to "how large must k be" as a function of rank, signal-to-noise, history size, missingness
and shift, checked against synthetic data where the truth is known and against real leaderboards.
We do not claim that nobody has studied cross-benchmark prediction; we claim the specific
combination above and the evidence for when it holds and when it does not. A negative finding
(selection does not matter beyond k>r, or low-rank structure is too weak on some leaderboards) is
reported as such.

## Verification status (see issue #5)

The report role opened Mazumder+10, Krause-Guestrin 2005, MMLU, BigCodeBench, MT-Bench and the others in `references.bib`. Still metadata only: Elahi+16, Nemhauser+78, Lei+18. Paul 2007 and Das-Kempe 2011 are cited in `idea/method_and_theory.md`; the report must open them before any statement beyond the textbook one. Original list kept below for the record.

## Not yet verified at the first writing (superseded)

Mazumder, Hastie, Tibshirani, *Spectral regularization algorithms for learning large incomplete
matrices*, JMLR 2010 (softImpute baseline); Krause & Guestrin, *Near-optimal nonmyopic value of
information in graphical models*, UAI 2005 (submodularity of MI under conditional independence). Both
are cited from memory; look them up first. Also to look for: IRT/computerized-adaptive-testing
foundations (e.g. Lord 1980) if the IRT baseline is run; Hendrycks+20 (MMLU) and Zhuo+24
(BigCodeBench), Zheng+23 (MT-Bench) from the starter list only if the paper uses those matrices.
