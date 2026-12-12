# Code, per-case results and verdicts (analysis)

Study: how many votes does it take to reverse a ranking claim ("model/team i is above j" in a Bradley-Terry fit), k*, and does k* follow from the statistical resolution of the claim (z, N_eff) across data-generating designs?
Designs: crowd (Chatbot Arena-55k), expert and LLM judge (MT-Bench human / GPT-4 judge), sports (NBA regular seasons 1947-2015), plus a synthetic grid.

## Layout
* `code/` the library `code/lbstab/` (BT-MLE, exact-refit attacks, cell-count search, noise yardsticks, Davidson, insertion, synthetic generator) and the scripts that make every table; `code/REPRODUCE.md` lists commands, runtimes, seeds, environment and what was abandoned.
* `results/` raw per-claim run tables (`arena/ mtbench/ nba/ boot/ pb/ exact/ insertion/ pubrank/ davidson/ controls/ synth/ noise/`), the tables the figures and tables read (`results/contract/*.parquet`, `results/derived/claims_all.parquet`, `results/curves_fig1.csv`),
  the verdicts (`results/hypotheses.csv`, `hypotheses_detail.json`, `h1_ratio.csv`, `h1_detail.json`, `h2_power.csv`, `h3_threshold.csv`). **`results/README.md` is the schema and the definitions of every column.**
* `results/PREREG.md` thresholds and definitions frozen before the full runs, with the deviations log (A1: Brief rev. 4 changes; A2: disconnected NBA/ABA claims excluded).
* `results/data_manifest.json` source, commit and sha256 of every input file (raw data are not in the repository).

## Quantities (identical everywhere)
Claim "i above j": gap = theta_i - theta_j > 0, reversed when the exact refit gives gap <= 0; z = gap / SE (sandwich, vote unit); k_best = smallest verified reversing budget found by one-shot influence ranking and sequential greedy (both with exact refit), a verified upper bound on k*;
tau = k_best / (z sqrt(N)) (total N); N_eff = 4 / SE_model^2 (Fisher); kappa = k_best / (z sqrt(N_eff)); rho = SE_sandwich / SE_model; tau_PB = the same tau on outcomes regenerated from the fitted model on the same graph (parametric bootstrap).
Tested claims: pair claims with z >= 2; censored (no reversal within N/3 votes) and trivial (k < 5) claims are counted beside every statistic.

## Verdicts (Brief rev. 4; `results/hypotheses.csv`)
* H1 supported: tau / tau_PB differs by at most 1.3x (removal) / 1.35x (flips) between designs at matched z (1.13 / 1.14 at matched z and k/N); raw tau at fixed z differs 3.3-4x between designs (the sqrt(N) of the design), which is the v1 criterion and would be "refuted" on its own. The Gaussian reference tau_G is not valid (tau_PB/tau_G = 0.4-0.7).
* H2, by unit (`interval_unit` column of `hypotheses.csv`). **Dataset level** (67 datasets, 64 of them NBA seasons; dataset-level bootstrap): exp(SD of the dataset intercept of log kappa_m) = 1.04 [1.01, 1.07] (removal), 1.15 [1.13, 1.17] (flips): supported, but almost entirely a within-sport statement. **Design level** (crowd, expert, LLM judge, sport): SD of the 4 design means exp 1.26 [1.21, 1.34] / 1.28 [1.24, 1.33], max/min of design means 1.53 / 1.77; the intervals are claim-level for the three single-dataset designs, so they do not bound the between-design spread and the verdict is **inconclusive (not identified)**, not supported. Detectable spread (`results/h2_power.csv`): a x2 effect of one design is not detectable, about x3 is.
* H3: the share of claims with k_best/k_lin in [1/1.5, 1.5] below the pilot threshold of k/N_eff is 0.996 (removal, threshold 0.218, 487 out-of-sample claims, 486 of them Arena) and 0.996 (flips, threshold 0.887, 2506 claims in 65 datasets). The linear budget is an accurate predictor of the exact one for flips almost everywhere, for removal only for k/N_eff,m below about 0.3 (0.84 at 0.5, 0.68 at 0.89): `results/h3_threshold.csv`.
* H3 at fixed small thresholds (`hypotheses.csv`, `h3_threshold.csv`): removal 1.00 at k/N_eff,m <= 0.1 (78 claims, Arena only, 3% of claims) and <= 0.2 (432 claims, Arena + 1 GPT-4 claim, 17%); flips 1.00 at <= 0.1 (343 claims, 13%) and <= 0.2 (794 claims in 8 datasets, 31%). Intervals with fewer than 3 datasets are claim-level and flagged so.
* Sensitivity to the z range (`results/hypotheses_zlow.csv`, `code/zlow.py`): H1-H3 on claims with z in [1, 2) (Arena 181 claims, NBA 1108; no MT-Bench claim in the range; none censored; 21% of the flip claims have k < 5). See the file for the rows.
* Decision guide (predicting k* without an attack) does not beat the plain z-and-N_eff baseline (`results/contract/guide_cv_summary.parquet`).

## Not done
Elo as a second NBA scorer, Arena-140k (not used), an ILP certificate of the exact optimum (cell-count search with multi-start relaxation is tightness evidence only), `order_shuffle` noise (BT-MLE is permutation-invariant), `separation_flag` (not recorded).
