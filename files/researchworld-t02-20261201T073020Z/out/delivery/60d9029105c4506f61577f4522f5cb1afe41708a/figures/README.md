Delivered figures (vector PDF, fonts embedded, 5.5 in wide, text >= 7 pt, sub- and superscripts included) and the `.log.json` each generator wrote (inputs, undrawn items). Generators: `figures/gen/` (in figtab-repo: `figtab/`), run from the paper-repo root on the files of `results/` (see the map at the end). A hollow marker is a point whose median is a lower bound (more than half of its runs censored) or a boundary outside the measured grid.

| file | shows | data |
|---|---|---|
| `f1.pdf` | C0: held-out accuracy only rises with weight decay 1 | `results/c0`, p=113, d=128, n=3831, 3 + 2 seeds |
| `f2.pdf` | regime map over (width d, training pairs n), with measured capacity M(d), fitted edge d_edge(n), data-side boundary n_hi(d) | `results/std53`, p=53, standard parametrization |
| `f2_ws.pdf`, `f2_p43.pdf` | the same map for the width-stable arm and for p=43 | `results/ws`, `results/p43` |
| `f3.pdf` | capacity curves, d_edge against the capacity-implied d_mem (bracket [d_mem lower, 32] where M is only a lower bound; edge inside the width grid filled, extrapolated hollow; bar from the interpolated d_mem to its upper bound, the first width whose M interval reaches n; n=1404 is labelled with the ratio of the fitted edge to that bound, 126.9/32 = 3.96; pre-registered band 1/4x to 4x), d_edge(n) | `results/std53` |
| `f4.pdf` | t_train99, t_val95 and their ratio against width at n = 1264, 1404, 1545; rows standard and width-stable | `results/std53/delay.csv`, `results/ws/delay.csv` |
| `f4_p43.pdf` | the same for p=43 at n = 924, 1109, 1294 | `results/p43/delay.csv` |
| `f4b.pdf` | slopes of ln t on ln d by arm with its status (C9); C10a and C10b against their frozen bounds | `results/claims/claims_v2b.json` (left), `claims_v2c.json` (middle, right) |
| `f4c.pdf` | C11: n_hi at d=64 against weight decay and learning rate, with the frozen prediction; mechanism slopes (t_train99: 2-step rerun with the interval of its bounds incl. seeds, and the 20-step grid bounds, not a CI) | `results/claims/claims_v2c.json`, `results/claims/c11_time_exponents_fine.json` |
| `f5_delay_theta.pdf` | optional, appendix: delay ratio t_val95/t_train99 against n at d = 16, 32, 64, 128 with the theta = 3, 10, 30 levels, the curve T3 cuts at three heights | `results/std53/delay.csv` |

Tables: `tables/c0.tex` (T1, C0 runs), `tables/steptime.tex`, `tables/t2.tex` and `tables/t2b.tex` (T2 scorecard in two tables, part a: capacity edge to the P3 slope; part b: width-stable contrasts, race, C11;  one row per claim and arm in the paper's claim names, columns claim and rule / arm and status / estimate / outcome; every number and verdict word is read from `results/claims/*.json` and, for the C8 position, the delta_ws-delta_std difference, the C10b detectable shift and the C11 decomposition, from experiment-repo `tables/claims/requests_rev21*.json` (now carried in paper-repo `results/claims/`, so no third argument is needed); P2 G(f) and the P3 top-two slope are read from `results/claims/v1_verdicts_*.json` (std53 = all 10 seeds, p43 and ws exploratory); no process column; C0 and C4-C7 are not rows; rows end in `\tabularnewline` because `\\` inside `\raggedright` cells is a line break; each part is one page at 5.5 x 9 in, 6.5 and 4.6 in tall), `tables/t3.tex` (T3 robustness: beta, r, delta per arm and delay criterion, and d_edge/32 at n=1404, 1545 for p=53; `--` = unbounded interval (upper end above 100), estimate above 100, fewer than three crossing widths, or n outside the width grid; the dashes are listed in `tables/t3.log.json`).

## Map: each figure and table of the paper to its script and command

Run everything from the paper-repo root with `sh figures/gen/make_all.sh` (arguments `[RESULTS_DIR=results] [OUT_ROOT=.]`); it rewrites `figures/*.pdf`, `tables/*.tex` and their `.log.json` (the inputs read and the items left undrawn). Inputs are only the files of `results/` named below, plus `figures/gen/steptime.csv` (a copy of experiment-repo `tables/steptime.csv`, the measured step times; it is not in `results/`). Environment: Python 3.11.2, matplotlib 3.11.2, numpy 2.4.6, pandas 3.0.6, scipy 1.17.1; the scripts use `python -I` and write no caches. Runtime for the whole set: about 1 min on one CPU. A rerun reproduces the delivered tables byte for byte and the figures up to the PDF creation date. `figures/gen/style.py` holds the venue's width (5.5 in) and minimum type size (7 pt).

| paper | file | script | command (from the repo root; `R=results`) | reads |
|---|---|---|---|---|
| Fig. 1 | `figures/f2.pdf` | `f2_regime_map.py` | `python -I figures/gen/f2_regime_map.py $R/std53/regime_counts.csv figures/f2.pdf --M $R/std53/M.csv --edge $R/std53/edge.csv --boundary $R/std53/boundary_n_hi.csv` | `results/std53/{regime_counts,M,edge,boundary_n_hi}.csv` |
| Fig. 2 | `figures/f3.pdf` | `f3_capacity_edge.py` | `python -I figures/gen/f3_capacity_edge.py $R/std53 figures/f3.pdf` | `results/std53/{M.csv,M_runs.csv,edge.csv,summary.json}` |
| Fig. 3 | `figures/f4.pdf` | `f4_delay_width.py` | `python -I figures/gen/f4_delay_width.py figures/f4.pdf --n 1264,1404,1545 --row standard=$R/std53/delay.csv --row width-stable=$R/ws/delay.csv` | `results/{std53,ws}/delay.csv` |
| Fig. 4 | `figures/f4c.pdf` | `f_c11.py` | `python -I figures/gen/f_c11.py $R/claims/claims_v2c.json figures/f4c.pdf --bounds $R/claims/c11_time_exponents_fine.json` | `results/claims/claims_v2c.json`, `results/claims/c11_time_exponents_fine.json` |
| Fig. 5 | `figures/f1.pdf` | `f1_c0.py` | `python -I figures/gen/f1_c0.py $R/c0 figures/f1.pdf` | `results/c0/c0_runs.csv`, `results/c0/raw/*.npz` |
| Fig. 6 | `figures/f4b.pdf` | `f_slopes.py` | `python -I figures/gen/f_slopes.py $R/claims/claims_v2b.json figures/f4b.pdf $R/claims/claims_v2c.json` | `results/claims/claims_v2{b,c}.json` |
| Fig. 7 | `figures/f2_ws.pdf` | `f2_regime_map.py` | as Fig. 1 with `ws` for `std53` and `figures/f2_ws.pdf` | `results/ws/*` |
| Fig. 8 | `figures/f2_p43.pdf` | `f2_regime_map.py` | as Fig. 1 with `p43` for `std53` and `figures/f2_p43.pdf` | `results/p43/*` |
| Fig. 9 | `figures/f4_p43.pdf` | `f4_delay_width.py` | `python -I figures/gen/f4_delay_width.py figures/f4_p43.pdf --n 924,1109,1294 --row p43=$R/p43/delay.csv` | `results/p43/delay.csv` |
| (unplaced) | `figures/f5_delay_theta.pdf` | `f5_delay_theta.py` | `python -I figures/gen/f5_delay_theta.py $R/std53/delay.csv figures/f5_delay_theta.pdf` | `results/std53/delay.csv` |
| Table 1 (robustness) | `tables/t3.tex` | `t3_robustness.py` | `python -I figures/gen/t3_robustness.py $R tables/t3.tex` | the per-arm `robust_crit_*/` directories of `results/{std53,ws,p43}` and `results/std53/edge.csv`; dashes are listed in `tables/t3.log.json` |
| Tables 2 and 3 (scorecard a, b) | `tables/t2.tex`, `tables/t2b.tex` | `t2_scorecard.py` | `python -I figures/gen/t2_scorecard.py $R tables/t2.tex` (part b is written next to it as `t2b.tex`) | `results/claims/*.json` (incl. `c11_time_exponents_fine.json`) |
| Table 4 (C0 runs) | `tables/c0.tex` | `t_c0.py` | `python -I figures/gen/t_c0.py $R/c0/c0_runs.csv tables/c0.tex` | `results/c0/c0_runs.csv` |
| Table 5 (step time) | `tables/steptime.tex` | `t_steptime.py` | `python -I figures/gen/t_steptime.py figures/gen/steptime.csv tables/steptime.tex` | `figures/gen/steptime.csv` |

The label of the first in-grid bound in the middle panel of Fig. 2 is the ratio of the unrounded edge to the bound, 126.86 / 32 = 3.96.
