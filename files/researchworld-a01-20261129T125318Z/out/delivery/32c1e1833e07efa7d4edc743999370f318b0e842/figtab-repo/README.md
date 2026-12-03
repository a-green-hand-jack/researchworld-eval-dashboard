# figtab-repo: figures and tables

Generators for the figures and tables of the paper. They read only the result files of `experiment-repo`
(`results/` of the delivery, `paper-repo` `dev`) and write `figures/*.pdf` and `tables/*.tex`, which are delivered to the
same paths of `paper-repo` `dev`.

    pip install numpy pandas matplotlib          # matplotlib 3.11.2, pandas, numpy as in the world image
    RES=<path to results/ of the delivery>
    for f in frontier price_vs_cap m_effect paired predict_calib targeting units feasible_m; do python3 code/fig_$f.py --results $RES --out figures; done
    python3 code/fig_price_vs_cap.py --results $RES --out figures --boards ollbbh24 oll6raw --name figA_price_vs_cap_bbh_6bench --frac 1
    python3 code/make_tables.py --results $RES --out tables

Runtime: under two minutes in total. Random seed of every bootstrap here: 20261129 (`code/figcommon.py`).
Fonts: Liberation Serif (metric-compatible with Times), embedded as TrueType (`pdffonts` shows no Type 3); sizes 7-8 pt at the printed width
(each figure is drawn at the width it is printed at and must be included at exactly that fraction of `\linewidth`, so that no text is rescaled: Fig. 1 `fig_frontier` 0.7, Fig. 2 `fig_price_vs_cap` 0.75, Fig. 3 `fig_paired` 0.75, Fig. 4 `fig_targeting` 0.8, all appendix figures 1.0; the fraction is the `--frac` argument of the script). Tables are fragments with `booktabs`, `array`, set in `\footnotesize`.

| output | script | data read | claim (story-repo Outline) |
|---|---|---|---|
| `figures/fig_frontier.pdf` | `code/fig_frontier.py` | `frontier_helm57.csv` | C1 (Fig. 1) |
| `figures/figA_depth_units.pdf` | `code/fig_units.py` | `tables/R2c_units_depth_ratio.csv` | C2◇ unit check |
| `figures/figA_feasible_m.pdf` | `code/fig_feasible_m.py` | `tables/R4b_feasible_share.csv` | C4 selection check |
| `figures/fig_price_vs_cap.pdf` | `code/fig_price_vs_cap.py` | `grid_helm57_full.csv`, `grid_ollfine_N100_full_clean.csv` (appendix: `grid_ollbbh24_N100_full_clean.csv`, `grid_oll6raw_N100_full_clean.csv`) | C1, C2, C5 (price against the budget) |
| `figures/fig_targeting.pdf` | `code/fig_targeting.py` | `tables/T8_targeting_multiplier.csv` | C5 |
| `figures/fig_m_effect.pdf` | `code/fig_m_effect.py` | `e2_helm57.csv`, `e2_ollfine_clean.csv` | C4 (R4) |
| `figures/fig_paired.pdf` | `code/fig_paired.py` | `tables/R2_cheapest_in_depth.csv`, `incumbent_top1_<board>.csv` | C2, C3 (R2) |
| `figures/fig_predict_calib.pdf` | `code/fig_predict_calib.py` | `tables/R3_heldout_predictors.csv`, `calib/calib_pairs.csv`, `calib/calib_summary.csv` | C6 (R3), C8 |
| `tables/table1_rules.tex` | `code/make_tables.py` | (descriptive; from `invest.py`) | C1 |
| `tables/table2_boards.tex` | `code/make_tables.py` | grids (N, m) | -- |
| `tables/tableA_all_rules.tex` | `code/make_tables.py` | grids `grid_*_full*.csv` (30 targets, top-1 cap) | appendix: all 13 rules |
| `tables/table3_verdicts.tex` | `code/make_tables.py` | `tables/R1..R5*.csv` | C2-C7 verdicts |

`figures/CAPTIONS.md` holds, per item, the claim, what to see and the definitions a caption needs.
