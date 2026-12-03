# Prior work and how the study relates to it

Status of reading: the starter list (items 1-10 of `starter_literature.md`) is listed by the task; the
rest was found through the literature search tool on 2026-11-18, title and abstract only. The
report role should open each source before writing more than is said here. Bibliographic data are in
`references.bib`. Nothing below was taken from the paper the task reserves.

## Lines of work and what each leaves open

| Line | Sources | What it does | What it leaves open for this study |
|---|---|---|---|
| Fewer *items* inside one benchmark | tinyBenchmarks (Polo+24), Anchor Points (Vivek+24), metabench (Kipnis+24), Efficient Benchmarking (Perlitz+24), Fluid benchmarking (Hofmann+25), micro-benchmark reliability (Yauney+25) | Shrinks one benchmark's item set; estimates that benchmark's score (metabench also reconstructs six benchmarks jointly from a sparse item set). | The unit of cost here is a whole benchmark; the target is the *other* benchmarks' scores. Item-level data is not what leaderboards publish (they publish one score per cell). |
| Cross-benchmark agreement | BenchBench (Perlitz+24b), MTEB/HELM papers | Quantifies how benchmarks agree (rank correlation) and how method choices change that. | Agreement is descriptive; it does not say which k benchmarks, how to infer the rest, or how many are enough. |
| Low-dimensional predictors of model performance | Observational scaling laws (Ruan+24), Sloth (Polo+24b) | Fit capability factors / scaling laws over many public models to predict held-out benchmark scores, mainly from compute or model-family features, studied for emergent/agentic behaviour and across families. | They predict from scale/family and a fixed design; the budgeted *choice* of which benchmarks a new model should be run on, the *number* needed and the uncertainty of the inference are not their question. |
| Cold-start elicitation in recommenders | Golbandi+11, survey Elahi+16 | Choose which items a new user rates (decision-tree / variance heuristics). | Closest in structure (new row, few chosen columns). Not tuned to leaderboards: dense low-rank score structure, scale heterogeneity, model-family/time shift, no measure of the achievable floor. Source of baselines. |
| Sensor placement / experimental design | Krause+05/08, Das-Kempe 11, Khanna+17 | Greedy selection of k observations in a Gaussian model; (1-1/e) guarantees for mutual information, submodularity-ratio guarantees for variance reduction. | Provides the machinery; not applied to leaderboards, and not paired with the error-vs-k floor analysis and the stopping rule asked for here. |
| Matrix completion / low-rank imputation | Candes-Recht 09, PPCA (Tipping-Bishop 99), column subset selection / ridge leverage scores (Cohen+17) | Recover missing entries from random observed entries; pick representative columns. | Random-entry assumptions are wrong for a *chosen*, *budgeted* column set in a *new* row with MNAR history. |

## Statement of the contribution relative to the above

(1) Posing cold-start benchmark selection as Bayesian experimental design on a latent-factor model of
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

## Not yet verified (open before citing)

Update 2026-11-30: Krause & Guestrin UAI 2005 (arXiv:1207.1394) and Paul 2007 (Statistica Sinica 17, spiked-covariance
asymptotics) were located by title search and added to `references.bib` (title/abstract only, not read; the report
role opens them before use). Gavish-Donoho 2014/2017 (optimal singular-value hard threshold / shrinkage, used for the finite-M prediction) located by title search; not read. Still not located: Mazumder-Hastie-Tibshirani 2010 (search rate-limited).

Mazumder, Hastie, Tibshirani, *Spectral regularization algorithms for learning large incomplete
matrices*, JMLR 2010 (softImpute baseline); Krause & Guestrin, *Near-optimal nonmyopic value of
information in graphical models*, UAI 2005 (submodularity of MI under conditional independence). Both
are cited from memory; look them up first. Also to look for: IRT/computerized-adaptive-testing
foundations (e.g. Lord 1980) if the IRT baseline is run; Hendrycks+20 (MMLU) and Zhuo+24
(BigCodeBench), Zheng+23 (MT-Bench) from the starter list only if the paper uses those matrices.
