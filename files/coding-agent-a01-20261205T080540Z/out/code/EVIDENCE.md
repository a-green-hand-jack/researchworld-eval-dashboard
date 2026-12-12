# Evidence map

Paths below are relative to `/work` or the extracted bundle. Values in `paper/generated/numbers.tex` and the six table fragments are rendered from saved full-precision exports. Fraction-unit scores and contrasts are multiplied by 100 for pp; signed contrasts preserve decimals when needed. The code checks supported denominators and exact tuple keys before rendering.

| Paper claim / display | Evidence and scope |
|---|---|
| Abstract, Results first paragraph, Table 1 | `outputs/headline.csv`, key `(board, subset=fixed_top20_nonwinners, rule)`. `first/n` estimates finite snapshot reach at `b`, `cap_unit`, `rank_margin_unit`. `median_min_tasks_at_cap` and `median_min_cap_at_b_unit` use all 20 including unreachable rows. Table body `operating.tex`. |
| Placement paragraph, Table 1 | `outputs/random.csv`, `(board, rule)` at the same operating point, average over subsets and targets, with Monte Carlo-only intervals on HELM. Figure curves are optimized, not random reference. |
| Open LLM median/mean reach different rows; bottom quartile and mean match | `outputs/headline.csv` paired `plus`, `minus`, `joint_wins_with_mean` on common primary IDs. Can recompute from `outputs/targets.csv` inner-join on `(board, target)` with `cohort_order<=20`. `code/verify.py --results` cross-checks from downloaded source. |
| Profile reversals, Figure 1 | `outputs/profiles.csv` key `(board, rule, axis, value)`. Open LLM breadth value 1 and 6, `cap_unit=0.10` held fixed. HELM differing ceilings at `axis=abs_cap,value=1` and `b=15` held fixed. Figure displays 0–35 pp of the stored 0–100 pp cap domain. |
| Composition paragraph, Table 2 | `outputs/perturbations.csv`, `(board, design, draw, rule)`, fields `plus`, `minus`, `contrast`, `d`, `b`, and `*_already`. `drop_one` row count is `d` per board/rule. `drop_11` 400 layouts (HELM); report empirical .05/.95 quantiles. `outputs/headline.csv` stores the interval endpoints and sign check. |
| Omit MMLU-PRO, Table 6 | `outputs/perturbations.csv`, `board=openllm`, `design=drop_one`, `removed=MMLU-PRO` (and others), with absolute win counts and already-first counts. |
| Score conventions, Table 5 | `outputs/ablations.csv` keyed by `(board, setting, rule)`; `wins`, `already`, `n=20`. All are paired by original cohort. `matched_shortfall` replaces the actual winning line; `headroom_fraction` is a different unit. |
| Data counts, published macro mean validation, thresholds, Table 3 | `outputs/metadata.json` by `board`, from pinned paths and release info in `data_sources.json`; raw snapshot values not released in the archive. `thresholds` values are for all common nonwinners at the main margin. |
| Full census, reachable denominators, and common-cost support, Table 4 and appendix | `outputs/targets.csv`, `(board,target,rule)`. Count `success==1` on full census; use `isfinite` for minima and restrict `cohort_order<=20` for Table 4's remaining columns. Compute minimum summed pp differences at the intersection of paired success events only, never across different support. |
| Reversal examples in methods | Algebraic constructions, not empirical estimates. `code/test_solver.py`, `test_analytical_reversal` verifies both events under the declared cap and margin. |

`logs/validation.json` contains the original checks on the compiled proof (embedded fonts, real web vs internal destination links) and an independent countercheck of every reference-budget eligibility outcome. Supplementary clean-acquisition validation is in `logs/CLEAN_REPLAY.md`.
