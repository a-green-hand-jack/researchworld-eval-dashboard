# Results: what each file is and what it is computed on

All numbers: RMSE in native score points (×100) over (held-out model, target benchmark) cells unless stated; 95 % family-clustered
bootstrap CIs (500 resamples, paired). Split, nesting, selectors, imputers and decision rules: `code/docs/protocol.md`.
Reproduce: `code/README.md`. Boards: `results/boards/` (dense matrices, task categories, families, one directory of three CSVs per board).

## Computed-on (by board)
| board | rows × benchmarks | families | split | pool/target per rep | repetitions (P/T splits × seeds) |
| --- | --- | --- | --- | --- | --- |
| mteb_eng (MTEB(eng,v2) tasks) | 88×34 | 38 | LFO (primary), LOMO (reference) | 24 / 10 | LFO 5×4, LOMO 5×2 |
| mteb_eng_clean | 87×34 | 37 | LFO | 24 / 10 | 5×2 |
| mteb_mult (MTEB(Multilingual,v2) tasks) | 77×104 | 31 | LFO | 73 / 31 | 4×4 |
| helm_fine (HELM Lite v1.13.0 sub-scenario units) | 89×28 | 68 | LFO | 20 / 8 | 6×2 |
| helm_core, livebench (5 tasks), open_llm | 90×10, 158×5, 4497×6 | 69, 42, 715 | exhaustive T×S, 5 family folds | all T of size 3, 2, 2 | exhaustive |
MTEB models are embedding models, not LLMs. Boards are dense (no missing cells). Synthetic: rank-r Gaussian factor model, `results/synth`.

## Files (figtab labels)
| label | file | one line |
| --- | --- | --- |
| `summary_curves` | `summary/summary_curves.csv` | per board × split × imputer × selector × k: RMSE (pts) with CI, standardised RMSE, R² vs column mean, Spearman, top-1/5, k=0 and full-pool RMSE; `mae`/`coverage90` columns are empty (not computed) |
| `summary_paired` | `summary/summary_paired.csv` | paired RMSE differences `diff = rmse_a − rmse_b` (>0: b better) with CI, vs k; `contrast_id` C1 (random vs ours, PA rank), C1-posthoc-cv-rank, C1p-* (best simple design vs ours, hindsight comparator), C2-* (offset vs best imputer), C3-* (random vs category-stratified), X-* (extra) |
| `kG_table` | `summary/kG_table.csv` | k_G (and k_ε at 0.25/0.5/1.0) with CI, gap-closed G at each k, per board × split × imputer × selector |
| `decisions` | `summary/decisions.csv` | one row per pre-specified contrast/hypothesis × board × split: estimate, CI, rule, verdict (H1/C5, H2/C1, K2/C1p, H3/C3, H4/C4, H5/C2) |
| `board_params` | `summary/board_params.csv` | r̂ (PA and CV), σ̂, ρ̂, μ̂, and the T2 predictions (k_G, k_ε) per board × split × rank rule |
| `spectra`, `leverage` | `summary/spectra.csv`, `leverage.csv` | correlation eigenvalues vs PA threshold; whitened leverage per benchmark |
| `c4_kG`, `c5_slopes`, `t1_plugin` | `summary/c4_kG_lfo_vs_lomo.csv`, `c5_slopes.csv`, `t1_plugin_vs_observed.csv` | LFO−LOMO k_G with CI; slope of log(error/floor−1) vs log(r̂/k) with CI; T1 plug-in vs observed MSE |
| `synthetic_cells` | `summary/synthetic_cells.csv` | per synthetic cell (r, σ², coherence spread, heteroscedasticity, rep, k): excess for random/QR/greedy, T2 prediction, r̂/k |
| `synthetic_*` | `summary/synthetic_{summary,t1_recovery,t3_coherence_bins,t5_by_M}.csv` | T1 recovery (42 cases), T2 slope/k predictions, T3 by coherence bin, T5 by M |
| `small_boards_*` | `summary/small_boards_{curves,paired}.csv` | exhaustive study on helm_core / livebench / open_llm |
| `category_shift` | `summary/category_shift_curves.csv` | mteb_eng, targets = one category; descriptive only (pool size varies, k_G not defined) |
| `per_case` | `raw/*/per_case.parquet`, `raw/*__small.parquet` (+ `rank`, `theory`, `fold_info`, `splits.pkl`) | the complete per-case set: every split × held-out family × selector × imputer × k |

## Findings in brief (full evidence in `decisions.csv`; each row says what it is computed on)
* T1 (exact error) holds: 42 synthetic cases, max |z| = 2.5, max relative error 0.3 %. T4 greedy ratio ≥ 0.86 of exhaustive on all synthetic cases, no violation.
* H1/C5 (law): on real boards the slope of excess/floor vs r̂/k is 1.6–2.6 (CI excludes 1) for MTEB and helm_fine; only mteb_mult with the PA rank has a CI containing 1. k_G within ×2 of the T2 prediction in all rows (mteb_eng CV rank 10 vs 12.6; mult 24 vs 23.9); k_ε within ×2 for MTEB CV rank. Synthetic slope 1.20, CI [1.13, 1.27].
* H2/C1 (pre-specified, PA rank): not supported on mteb_eng, mteb_eng_clean, mteb_mult (CI includes 0); supported on helm_fine and mteb_eng LOMO. With the post-hoc CV rank supported on every board, at 0.5–0.8 pts. C1′ (hindsight comparator, `K2/C1p`): not supported on MTEB — the wrapper is at least as good as ours; supported on helm_fine with PA rank only.
  **C1′ as the Brief states it (`K2/C1p-train`: comparator = the simple design with the lowest *training-side* LOMO-ridge error per split × held-out family × k; held-out rows unused):** the wrapper is chosen in 95–98 % of cells (`c1p_trainside_choice_counts.csv`), so it is the wrapper vs ours. PA rank: ours is worse than the comparator on mteb_eng (−1.0 pt mean, CI excludes 0), mteb_eng_clean and mteb_mult, better on helm_fine (+0.7). CV rank (post-hoc): not supported on mteb_eng, eng_clean, helm_fine (mean diff −0.06, +0.03, +0.02, CIs include 0); ours worse on mteb_mult (mean −0.26; CI excludes 0 at some k in [r̂, 2r̂], upper bound up to 0.05 at others). No board shows ours beating the training-side best simple design.
* E7 M-sweep (`summary/m_sweep.csv`, mteb_eng LFO, whole families kept until ≥24/40/60 models; 4 draws × 5 P/T splits each; ppca-cv imputer): wrapper − ours-cv RMSE is −0.25…−0.42 pt at M≈26 (k=4–12; wrapper better, CIs include 0), ≈0 at M≈40 and −0.44…0 at M≈65 (CI excludes 0 only at k=4). Random − wrapper and random − ours-cv are positive at every M (0.6–2.2 pt). **No evidence that the label-free selector beats the wrapper at small M** (the "label-free beats wrapper at small M" part of K2 is not supported).
* Slope diagnostic (`c5_slopes.csv`, column `variant`; post-hoc, labelled; random S, ppca-cv, CV rank): `main` slope 2.6 [2.4, 2.7] on mteb_eng; restricting to k ≤ |P|/2 gives 1.7 [1.6, 1.8]; regressing on log(r̂(1/k − 1/|P|)) (the without-replacement/finite-pool form: the floor is the full-pool imputer and S is drawn from a finite pool) gives 1.05 [0.99, 1.09] on mteb_eng LFO, 0.99 [0.95, 1.03] on LOMO, 1.01 [0.94, 1.09] on eng_clean, 0.99 [0.93, 1.03] on helm_fine, 0.80 [0.76, 0.85] on mteb_mult (k ≤ |P|/2 on the plain axis: 1.01 [0.93, 1.10]). So the excess exponent on real data is mostly the finite-pool saturation at k → |P|; the finite-pool form is a heuristic correction chosen after seeing the slopes and not derived in `theory/`; the pre-specified C5 verdict (slope CI contains 1 on the plain axis) is unchanged.
* H3/C3: category stratification equivalent to random (all three imputers) on mteb_mult; equivalent for the PPCA imputers on mteb_eng_clean and, with CV rank, on helm_fine and mteb_eng LOMO; on mteb_eng LFO stratified is better by about 0.15–0.3 pt (CI excludes 0), so not equivalent there.
* H4/C4: LFO and LOMO k_G equal or within 1 grid step on mteb_eng; not supported.
* H5/C2: offset is worse than the best imputer by 1.5–2.5 pts on all MTEB boards and helm_fine, 1.5 on helm_core, 1.5 on open_llm, 0.45 on livebench: not supported anywhere (livebench closest).
* Real-data k_G (ppca-cv, random S): mteb_eng 10 of 24, mteb_mult 24 of 73, helm_fine 10 of 20; wrapper 4, 8, 4.
* K2/TOST-wrapper-vs-ours-cv (new): ours-pvgreedy-cv vs wrapper, PPCA CV imputer, k in [r_cv, 3 r_cv], 95% CI inside the H3 margin: equivalent on mteb_eng LFO, mteb_eng_clean and helm_fine; wrapper better at some k (CI excludes 0) on mteb_eng LOMO and mteb_mult; label-free CV rank is post-hoc.
* M sweep (`m_sweep.csv`), correction to the earlier note: with the PPCA-CV imputer the wrapper is never better than label-free ours-cv: 12 of 33 M x k cells favour the wrapper (CI excludes 0), none favour ours-cv. With the RIDGE imputer (ours-cv chooses S label-free, ridge fits on it) ours-cv beats the wrapper in 8 of 33 cells (M about 40: k = 8, 12, 16, 20; M about 65: k = 10, 12, 16, 20; diff 0.1-0.5 pts, CI excludes 0) and the wrapper beats it in 10; at M about 24 (the only size <= 30) the wrapper is better in 3 of 11 cells (CI excludes 0) and ours-cv in none, for both imputers. The imputer matters; the Brief's rule (wrapper-ours CI excludes 0 at some M <= 30) is not met for either imputer.

## Not done / not produced
MAE and 90 % coverage (columns empty); temporal split (model dates are in `*_models.csv` but unused); missing-rate / MCAR sweeps and natural-sparse variant (boards are dense);
M sweep beyond mteb_eng and beyond three sizes (the real-data sweep is `m_sweep.csv`; synthetic: `synthetic_t5_by_M`); adaptive baseline (T6) and the K7 pseudo-board rule; soft-impute, IRT, tree imputers; Sloth (dropped), OSL (PCR substituted), IRT/metabench (not run);
the training-side C1′ comparator on the LOMO runs (LFO only; the comparator criterion is LOMO ridge, not the PPCA error of each imputer); the exhaustive oracle on MTEB; two-way (family × split) uncertainty; ≥20 splits for boards other than mteb_eng.
