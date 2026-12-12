# results/: what each file is

Every table has a `<name>.meta.json` (script, git commit, snapshot, seed, creation time); raw per-run CSVs are in `raw/`, the commands in `code/REPRODUCE.md`. Board names are `helm_mmlu` (m = 57, N = 79, all 79 models are targets),
`ollb_bench` (m = 6, `contents` snapshot, main slice N = 2179, top-30 targets), `ollb_sub` (m = 39 sub-tasks from the `results` snapshot, N = 2083, top-30), `ollb_bench_raw` (the six benchmark means of the same sub-task scores; the matching "bundled" board of `ollb_sub`). Rules: mean, zmean, median, min, borda (mean win rate = Borda), plurality, copeland; `meanh` is the hierarchically weighted mean that reproduces the OLLB official score at sub-task level.
`headline.json` holds the numbers the paper quotes (with CIs, board, B and unit); `verdicts.csv` the pre-registered R1-R5 tests with a `conditions` column (where each verdict was tested).

Differences from `DATA_CONTRACT.md`: `price.csv` gives `k_star`, `depth_at_kstar`, `depth_star`, `B_star`, `solver`, `opt_gap` (relative MIP gap reached; `opt_gap` > 0 means the plan is feasible and verified but the price is an upper bound),
`verified` (the plan re-checked with the rule); prices are in points of the board's own scale (`unit` = points) unless stated; empty = not feasible/not defined, never 0.
`verdicts.csv` has rows R1, R2, R3, R3-transfer (the pre-registered fit-on-one-board test), R4, R5; verdict `supported`/`partial`/`failed` is relative to the pre-registered statement in the `statistic` and `threshold` columns (for R2 and R3 'supported' means no dominance / gap not sufficient; see `detail`).
Not in the contract (appendix): `e5_summary`, `e6_*`, `e7_*`, `spillover_*`, `units_tau`, `r1_detail`, `predictors_within`.

Known limits that hold across the files: (i) rows solved to the 30 s (HELM) / 60 s (OLLB) time limit are upper bounds (`opt_gap`; 1.6% of HELM E1 rows, 1.1% of m = 39 rows, all Copeland/Borda/plurality); (ii) prices are under the boost model of the Brief (static single developer, independent boosts, ceiling clip), not training claims;
(iii) the m = 39 board has no MMLU-Pro subjects (one MMLU-Pro task), so it is a coarser "free" board than planned; (iv) top-30 targets share families, so every CI is a cluster bootstrap by family (and incumbent where stated).

## Notes added after the figtab request (#5)
- `verdicts.csv`: `claim` states the hypothesis the `verdict` is about (verdict `supported` = that claim is supported; `failed` = it is not); `threshold` is the rule for that claim. For R1, `value` is a share and `diff_mean` is the paired mean difference in k/m, with `ci_lo/ci_hi` bracketing that difference (`ci_for` says what each CI is for). R3 `failed` means the gap alone explains >= 90%, i.e. the predictors are not needed (mean, zmean).
- `m_effect_by_m.csv`: mean ratio and difference of breadth fractions (median-type / mean-type) per m with a CI (HELM: bootstrap over subset draws within m; OLLB: cluster bootstrap by target family). HELM m=57 is the full board (one draw), so it has no CI.
- `paired.csv`: `mean_log_ratio` = mean of ln(price_a / price_b), positive when rule a costs more; zero-price targets (already first) and infeasible ones are excluded, and counted in `n_zero_price_excluded`, `n_infeasible_excluded` (no floor). `ci_lo/ci_hi` is the union of the family and incumbent cluster bootstraps; with the `own` incumbent the incumbent scheme has few clusters, so `ci_lo_family/ci_hi_family` (family clusters only, `n_family_clusters`) are given too; `ci_informative` is true when there are >= 5 family clusters.
- `price.csv` / `paired.csv` on `ollb_sub` now include `meanh` (official hierarchical mean, top-30 targets, `points`); `mean` is the flat mean there.
