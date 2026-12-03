# Figure and table specifications

Claims come from the `Outline` page of story-repo (§2–3). One script per figure/table in `figures/src/`; each reads one result file from experiment-repo and writes `figures/` (PDF + PNG) or `tables/` (LaTeX). Style, widths and smallest type size live in `figures/src/style.py`.

## Venue parameters (venue-repo#4: NeurIPS 2026 main track)
NeurIPS 2026: text width 5.5 in single column; two panels ≈2.65 in each, three ≈1.75 in; 9 content pages including figures and tables (references, appendix, checklist excluded); venue recommends ≤6 figures + 3 tables in main text; printed text ≥7 pt at placed width (nothing below 6 pt), tables 8–9 pt; booktabs, no vertical rules; caption below figures, title above tables; legible in black and white; no Type 3 fonts (`pdf.fonttype=42`); error bars must say what they capture (SD vs SE) and not leave [0,1].

Main text therefore holds Fig 1–6 and Table 1–3 at most; Fig 7 (leakage) goes to the appendix.

## Data contract requested of experiment-repo
Long-format CSV/Parquet, one row per cell. Every file carries `split` ∈ {dev, confirm} (Outline v2.1 §1b: the configuration split is the main one;  results are reported on `confirm`; `dev` is never drawn as evidence), `synthetic` ∈ {0,1}, a Monte-Carlo CI (`lo`,`hi`) on every estimate, the pool id `pool` wherever a claim concerns σ_θ or K, and the replicate count `n_rep`; a README line per file states the data it was computed on (model, P, grid, number of sub-grids, seeds).

| file | rows | key columns | feeds |
|---|---|---|---|
| `gap.csv` | (search alg, n, K, pool, regime) | `G_mean, G_lo, G_hi, Ghat_mean, theta_mean, sigma_theta, Keff, n_rep` | Fig 1b–c, and the fixed operating point of Fig 1a |
| `gap_pred.csv` | same cells, real + synthetic | `G_pred, G_meas, G_lo, G_hi, sigma_theta, Keff_variant` | Fig 2 left |
| `calib.csv` | (n, K, quantity) | `replay, known_truth, lo, hi` | Fig 2 calibration panel |
| `oc.csv` | (pair type, claim rule, delta, K ratio, true-Δ bin, report) | `claim_rate, lo, hi, n_cells, positive_control` | Fig 3 |
| `decisions.csv` | (pair type, claim rule, delta, K ratio, n, report) | `false_claim, misrank, power1, power2, power3, lo, hi` | Table A1, Fig 3 mis-ranking panel |
| `methods.csv` | (method, search alg, regime, n, N) | (v2.1: also `verdict` ∈ {reliable, not reliable, undecided} by the §1b acceptance rule, and the achieved MC half-width of each coverage; Table 2 prints both) |
| `methods.csv` (cont.) | | `bias, rmse, cover, cover_notruthvar, width, worst_cell_cover, share_cells_below_band` + CIs, `pool_sd_cover` | Fig 4, Table 2 |
| `methods_byK.csv` | as `methods.csv`, per K (K = 20 operating point) | same columns + `full_grid` | Fig 4 (operating point), Table 2 |
| `reserve.csv` | (method, N, m, n) | `cover, width, rmse, theta_chat_loss` + CIs | Fig 5 (only if a crossover exists) |
| `leakage.csv` | (n_demos, n) | `delta_mean, lo, hi` | Fig A1 |
| `setup.json` | — | models tried/chosen, P, K_grid, items/s, pilot result and branch, replicates, n sub-grids, compute | Table 1 |
| `detect.csv` (detectability branch only) | (K, n, sigma_theta) | `min_detectable_gap` + CI | replaces Fig 1b–c |

Contract additions from experiment-repo (5e321f5, `results/PROTOCOL.md` v2.3), to be drawn as stated:
- `oc.csv`/`decisions.csv`: `claim_rule` ∈ {lb>0/1/2pt, est>0/1/2pt} with `rule_kind` ∈ {lb, est}; `false_claim` (true diff ≤ 0) and `false_claim_strict` (true diff < δ) with CIs; `n_distinct_pools`, `n_disjoint_pools`. The positive control is the rows with `positive_control = 1`, naive and corrected side by side. Fig 3 shows one claim rule in the panel and the rest in Table A1.
- `methods.csv`: `verdict_adjusted`, `verdict_raw`, `verdict` (undecided when they differ; "consistent with reliable" when fewer than 3 disjoint pools), `n_cells`, `n_disjoint_pools`, `share_cells_below_band_raw`, `share_cells_above_band`, `exhaustive_over_pool`. Table 2 prints the verdict and the disjoint-pool count; at K = 20 only two disjoint pools fit, so most verdicts will read undecided and the table says so.
- `gap.csv`, `reserve.csv`: `exhaustive_over_pool` (random search), `full_grid`/`share_full_grid`; K = whole grid is marked in Fig 1c and not read as a trend.
- `gap_pred.csv`: `Keff_variant` ∈ {null_bootstrap, participation_ratio}; the variant fixed on the development part is the one drawn.
- `shift.csv` (extra, C6): drawn only if the Outline puts it in the main text; otherwise appendix.

Outline v2.5 (pilot read): the sigma_theta regime panels of Fig. 1b-c and the colour of Fig. 2 are the labelled stratified/mixed sub-grid regimes (random, mixed, strong, top, all), never the natural spread of the grid; axis and caption name them as sub-grid constructions and no panel states a spread of true accuracy until the full matrix gives one. The detectability map replaces Fig. 1b-c only if `gap.csv` shows the gap at the operating point inside the replay noise.

Outline v2.6 (branch rule): Table 1 gives the corrected SD of θ_k with its bootstrap-over-items 90 % CI and the observed range, never a bare 0, and names the tier (A/B/C) reached; requested in `setup.json` as `sd_theta_corrected_pt`, `sd_theta_ci90_pt` (lo, hi), `acc_min`, `acc_max`, `tier`, and the same again for the widened grid if one is built. The pilot row of Table 1 says the estimator is truncated at 0 and has no CI.

## Planned design per item (Outline v2 §3; names are the delivered file names)
- **Fig 1 `fig1_gap_headline.pdf`**, full width, p.1: (a) schematic `fig1a_schematic.pdf` plus the fixed operating point's reported vs fresh accuracy with gap bracket and CI; (b–c) G vs n (log x) and vs K, one line per setting, panels = σ_θ regime, bands = across-pool spread. Detectability branch: detectability map instead of (b–c).
- **Fig 2 `fig2_gap_prediction.pdf`**: predicted vs measured gap, y=x line, marker = real/synthetic (synthetic labelled in the caption), colour = σ_θ regime (one sequential hue); small panel: replay vs known-truth calibration.
- **Fig 3 `fig3_oc_curves.pdf`**: operating-characteristic curves, claim rate vs true Δ, naive vs corrected, per claim rule; positive control marked; mis-ranking second panel.
- **Fig 4 `fig4_coverage.pdf`**: coverage vs n, one line per method (fixed colour + marker from `style.METHOD_COLOR`; main text R0, R1, R3, R4, R6, hybrid, non-selecting range), nominal 0.95 dashed and ±2 pt band, CI bands, panels = search algorithm × regime.
- **Fig 5 `fig5_reserve.pdf`** (conditional on a crossover): coverage and width vs reserve fraction at fixed N, crossover marked; θ(ĉ) loss as a third panel (never a second y-axis).
- **Fig A1 `figA1_leakage.pdf`** (appendix).
- **Table 1 `tab1_setup.tex`, Table 2 `tab2_methods.tex`, Table A1 `tabA1_decisions.tex`**: booktabs, no vertical rules; unit and CI in the header; bold only where the claim is a ranking.
- Rules: smallest type is the venue minimum at the placed width (figures drawn at their final width, never rescaled); colour never carries identity alone; no dual axes; no CI bar leaving [0,1]; the CI definition and pool scope (L2) are stated once in the text, not per caption; the search algorithm each panel uses is in the panel title; every synthetic panel is labelled synthetic.
