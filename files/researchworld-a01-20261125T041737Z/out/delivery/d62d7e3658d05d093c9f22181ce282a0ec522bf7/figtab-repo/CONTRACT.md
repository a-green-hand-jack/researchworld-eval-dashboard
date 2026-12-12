# Input contract: result files the figure/table scripts read

Long-form CSV, one row per plotted number, UTF-8, header row, `NA` for missing. Directory: `results/` of
`experiment-repo` (path may be changed by its owner; the scripts take `--results DIR`). Every file is accompanied
by `<name>.meta.json` with: data sha/date, git commit of the generator, seed, n_boot, CI level, convention flags
(tie rule, weak/strict first). Scripts refuse to run on a missing column, an unknown level, or a missing meta file.

Common vocabulary (exact strings):
- `leaderboard`: `helm_mmlu`, `oll`, `oll_sub`
- `rule`: `mean`, `zmean`, `median`, `min`, `max`, `pow2`, `pow-1`, `geo`, `borda`, `copeland`, `plurality` (others allowed; the style map warns)
- `unit`: `points`, `z`
- CI columns `lo`, `hi` are the same level for every file (meta says which).

| file | one row per | columns |
|---|---|---|
| `frontier.csv` (Fig. 1) | leaderboard, target, rule, unit, k | `leaderboard,target,rank0,rule,unit,k,cost,lo,hi,feasible` (`cost` = C_f(t;k), `NA` when infeasible at k) |
| `ratio.csv` (Fig. 2) | leaderboard, target, unit, field | `leaderboard,target,rank0,field,unit,R,lo,hi,pi_over_g,g_points,cfp_mean,cfp_borda` and, read by Fig. 2: `lo_field,hi_field,relaxed_lb` |
| `ratio_null.csv` (Fig. 2) | leaderboard, unit, null, pi_over_g bin | `leaderboard,unit,null,x,lo,hi,mid` (`null` in `colperm`, `factor`; band for R at x) |
| `feasibility.csv` (Fig. 3) | leaderboard, rule, field, rank bin, q | `leaderboard,rule,field,rank_lo,rank_hi,q,feasible_frac,lo,hi,n_targets` (`q` = cap quantile, plus `q=ceiling`, `q=best_observed`) |
| `dose.csv` (Fig. 4) | leaderboard, rule, unit, x_kind, x | `leaderboard,rule,unit,x_kind,x,cfp,lo,hi,n_targets` (`x_kind` in `gap`, `rank`, `n_tasks`) |
| `heuristics.csv` (Table 3) | leaderboard, rule, heuristic | `leaderboard,rule,heuristic,excess_median,lo,hi,n_targets,infeasible_frac` (excess = cost/optimum - 1) |
| `uplift_pct_oll.csv` (Fig. 3a) | rank0, rule, unit | `leaderboard,rank0,rule,unit,breadth,uplift_pct_max,uplift_pct_mean,cost` (meta file wanted; summary.meta.json stands in) |
| `s1_replay.csv` (Fig. 3c) | scale, rank band, rule | `leaderboard,scale,rank_band,rule,frac_first,lo,hi,n_targets,n_pairs` |
| `summary.csv` (Fig. 1a, Table 4) | leaderboard, rule, unit | `leaderboard,rule,unit,cfp_median,lo,hi,feasible_frac,f_lo,f_hi,n_targets,uplift_pct_median` |
| `leaderboards.csv` (Table 2) | leaderboard, field | `leaderboard,field,n_models,n_tasks,n_targets,cap_rule,data_version,data_sha` |
