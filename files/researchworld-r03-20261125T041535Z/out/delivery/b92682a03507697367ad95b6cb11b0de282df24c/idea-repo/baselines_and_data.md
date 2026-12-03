# Baselines, methods and data for the study (supply to experiment-repo)

Status of each reference: **checked** = title/abstract found and read via the literature search; **to check** = known to the idea role but not opened this turn; the report role must verify before citing.

## Closest work (positioning)
| Work | Relation | Status |
| --- | --- | --- |
| Polo et al., tinyBenchmarks, arXiv:2402.14992 | fewer *items* per benchmark; IRT-based estimators | checked (abstract) |
| Vivek et al., Anchor Points, EACL 2024 (doi 10.18653/v1/2024.eacl-long.95) | representative items | checked (abstract) |
| Kipnis et al., metabench, arXiv:2407.12844 | sparse benchmark from 5000 models | starter list |
| Ruan, Maddison, Hashimoto, Observational Scaling Laws, arXiv:2405.10938 | low-dim capability space predicts downstream | starter list |
| Polo et al., Sloth, arXiv:2412.06540 | skills scaling laws across families | starter list |
| Perlitz et al., BenchBench, arXiv:2407.13696 | benchmark agreement; methodological sensitivity | starter list |
| Hendrycks et al. MMLU 2009.03300; Muennighoff et al. MTEB 2210.07316; Liang et al. HELM 2211.09110; Zheng et al. MT-Bench 2306.05685; Zhuo et al. BigCodeBench 2406.15877 | the data/benchmarks | starter list |
| Candès & Recht, Exact matrix completion via convex optimization (Found. Comput. Math. 2009, doi 10.1007/s10208-009-9045-5) | matrix completion theory | checked (abstract) |
| Mazumder, Hastie, Tibshirani, Spectral regularization algorithms for learning large incomplete matrices (JMLR 2010) | Soft-Impute | to check (not returned by search) |
| Tipping & Bishop, Probabilistic PCA (JRSS-B 1999, doi 10.1111/1467-9868.00196) | factor model with EM / missing data | checked (abstract) |
| Krause, Singh, Guestrin, Near-optimal sensor placements in Gaussian processes (JMLR 2008, doi 10.5555/1390681.1390689; ICML 2005) | MI design, submodular greedy | checked (abstract) |
| Das & Kempe, Submodular meets Spectral, arXiv:1102.3975 | submodularity ratio, greedy subset selection | checked (abstract) |
| Mahoney & Drineas, CUR matrix decompositions, PNAS 2009 (doi 10.1073/pnas.0803205106) | column subset selection | checked (abstract) |
| Cold-start item selection for new users in recommenders (e.g. arXiv:2010.14013) | same design problem in recsys | checked (abstract) |
| Computerized adaptive testing with IRT (e.g. catR, doi 10.18637/jss.v048.i08) | adaptive item choice for a new examinee | checked (abstract) |
| Pukelsheim, Optimal Design of Experiments (A-/D-optimality) | textbook | to check |
| Salakhutdinov & Mnih, Bayesian PMF; Rendle et al. cold-start | recsys predictors | to check |

No page that studies "predict a new model's scores on other benchmarks from a few benchmarks" was opened. The searches were on adjacent method topics only (matrix completion, sensor placement, CUR, item-level reduction, CAT, cold-start). Nothing from the objective's forbidden list has been encountered so far.

## Methods to implement (idea role's choice of what the study compares; how to run is analysis's)
Predictors: column mean; mean-shift (new row mean over observed minus column means over the same); regress on mean of observed; multi-output ridge on the k observed (training missing entries imputed by iterative imputation, or per-pattern fit); kNN over models; PCA/reduced-rank regression; PPCA/factor analysis EM with missing data and conditional-mean prediction (core); Soft-Impute and ALS with ridge fold-in for the new row; Rasch/2PL IRT on logit scale; random forest / gradient boosting with NaN support. Selectors: as in the Brief. Rank choice by held-out likelihood, parallel analysis or marginal likelihood.

## Data (versions)
- MTEB: `embeddings-benchmark/results` at commit 6dabbcc68c28ea5f180ce7df79347b3ca9cc6383 (CC0), main score per task (`main_score`), average over splits/languages; exclude tasks/models with too few entries (keep a stated threshold).
- Open LLM Leaderboard v1 archive: HF dataset `open-llm-leaderboard-old/results`, revision `23474373f8874f9057d23b97e5a41e911d2721c5` (last modified 2024-07-18, ~10,160 files, ~73 MB, no licence declared in the API). Each file has 62 benchmark results (`acc`/`acc_norm`, `acc_stderr`, mc2 for truthfulqa) and a timestamp in the file name: gives dense rows, known sampling s.e. and a time axis. Many files are fine-tunes of the same base (families): split by base-model family or by organisation, deduplicate repeated runs.
- Open LLM Leaderboard v2 `open-llm-leaderboard/contents` (commit 9c09a7ca…, 6 benchmarks), HELM Lite v1.13.0 (91 × 10), LiveBench judgments (commit 9704e5da…): small-N cases for conditions where N is small and k ≤ N−1.
- Synthetic: rank-r Gaussian factor matrices with known noise and controlled coherence for T1–T5.

## Notes after idea review 1 (see Brief D1–D9; target set T fixed independently of the chosen S (rev 3))
- MTEB candidate pool P: choose the benchmark set with complete coverage for ≥100 models (threshold varied); organisation = model-name prefix for leave-organisation-out; flag models trained on MTEB train sets from the results' model metadata if present.
- OLLB-v1: families by base model/organisation (parse the model name and `config_general`); deduplicate re-runs by keeping the latest file per model; flag merges. Sampling floor from `acc_stderr`. Licence not declared: record in the repro notes. Cost proxy: number of questions per task (from `config_tasks`/`summary_tasks`).
- Baseline tuning: all selectors/predictors tuned by inner CV on training models only.
- Pool/targets: P defined from coverage only; split into candidate pool C and fixed target set T (~20 % of P, repeated stratified folds); per-benchmark spread and column means from training models only.
