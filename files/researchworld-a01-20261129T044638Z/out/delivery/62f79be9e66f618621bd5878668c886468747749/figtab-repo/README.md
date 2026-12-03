# Figures and tables (figtab-repo)

Run from anywhere: `python3 figures/make_<id>.py` reads only `results/summary/` (override the directory with `RESULTS_DIR=<path to results>`), writes `figures/<id>.pdf` (vector, TrueType fonts embedded) or `tables/<id>.tex`, and a preview PNG to `/tmp`. Shared look (colour, marker, line style and order per rule, text sizes >= 7 pt at final size) is in `figures/style.py`. No number is typed by hand.

| Float | Size (in) | Script | Inputs (`results/summary/`) |
|---|---|---|---|
| `fig_teaser` | 5.5 x 2.0 | `make_fig_teaser.py` | `e3_frontier.csv` |
| `fig_frontiers` | 5.5 x 2.9 | `make_fig_frontiers.py` | `e3_price_vs_B.csv`, `e1_price_table.csv` |
| `fig_m_effect` | 5.5 x 3.75 | `make_fig_m_effect.py` | `e2_helm_subsets/{r4_ratio_by_m_B,depth_per_task_by_m}.csv`, `r4_olb_levels_{ratio_ci,depth}.csv` |
| `fig_breadth_vs_B` | 5.5 x 2.9 | `make_fig_breadth_vs_B.py` | `r6b_breadth_curves.csv`, `r6_Bx_per_target.csv`, `r6c_Bx_vs_Bplaus.csv`, `e1_pairwise_rules*.csv` |
| `fig_predictors_calibration` | 5.5 x 2.55 | `make_fig_predictors_calibration.py` | `r3_gap_sufficiency.csv`, `e4_predictors.csv`, `calibration_bplaus.csv`, `calcap_summary.csv` |
| `tab_verdicts` | full width | `make_tab_verdicts.py` | `r1_verdicts_by_B.csv`, `r2_dominance.csv`, `r3_gap_sufficiency.csv`, `e2_*_subsets/r4_slope*.csv`, `r5_agreement.csv`, `r6a_closed_form_check.csv`, `r6c_Bx_vs_Bplaus.csv` |

Appendix tables (booktabs, `\input`-able, shared helpers in `figures/tabutil.py`):

| Table | Script | Inputs (`results/summary/`) |
|---|---|---|
| `tab_price`, `tab_price_common`, `tab_price_variants` | `make_tab_price.py` | `e1_price_table.csv`, `e1_price_table_common.csv`, `e1_variants/e1_price_table.csv` |
| `tab_e5_strategies` | `make_tab_e5_strategies.py` | `e5_strategies.csv`, `e5_uniform_multiplier.csv` |
| `tab_bundled` | `make_tab_bundled.py` | `bundled_summary.csv` (dagger = fewer than 15 targets) |
| `tab_e7_caps`, `tab_e7_size` | `make_tab_e7_caps.py` | `e7/e7_cap_table_<board>.csv`, `e7/e7_feasible_by_size_<board>.csv` |
| `tab_variants` | `make_tab_variants.py` | `slice_agreement.csv` |
| `tab_noise_pfirst`, `tab_noise_margin` | `make_tab_noise.py` | `e6_summary.csv`, `e6_margin_by_c.csv` |
| `tab_r5_units` | `make_tab_r5_units.py` | `r5_agreement.csv`, `r5_rule_ranks.csv` |
