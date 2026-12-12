Figures are PDF (vector, fonts embedded, 5.5 in wide, smallest type 7 pt), made by the scripts in `figures/src/` (copy of
`figtab-repo/figures/`) from the canonical result files in `results/`. Regenerate everything with
`sh figures/src/make_all.sh results <outdir>`; each output has its input-file hashes in `figures/prov/<ID>.prov.json` and a
caption stub in `figures/captions/<ID>.caption.txt` (definitions from the scripts and `results/README.md`; counts read from the
result files). Tables: `tables/T{1,2,3,4}_*.tex`, `T5a_*.tex`, `T5b_*.tex` (booktabs `tabular` fragments with their own `\scriptsize` group in T2/T3, caption stub and provenance beside each in `tables/`; compiled alone they are 5.0 and 4.9 in wide at 10 pt body text).

Heights as delivered (all 5.5 in wide; measured from the PDFs): F1 1.9, F2 2.0, F3 2.2, F4 2.5, F5 2.1, A1 2.4 in. F2, F3 and F5 were shortened from 2.3, 2.5 and 2.4 in on request.

| File | Script | Inputs | Notes |
|---|---|---|---|
| F1_setup.pdf | fig1_setup.py | none (schematic) | |
| F2_errcurve.pdf | fig2_errcurve.py | curves, reference, kstar | both sources, organisation-held-out |
| F3_selector_predictor_{ollb1,mteb}.pdf | fig3_selector_predictor.py | curves, selector_diffs | one file per source; ridge omitted where it fell back to the zero predictor |
| F4_synth.pdf | fig4_synth.py | synth_t1, synth_exponents | Tobit exponents |
| F5_calibration_{ollb1,mteb}.pdf | fig5_calibration.py | calibration, decision | one file per source, four conditions (i.i.d., org.-held-out, later 60 %, top 20 %); the script draws a source only when `decision.csv` has rows for all four; OLLB-v1 is delivered (appendix) |
| A1_coverage_vs_k_{ollb1,mteb}.pdf | figA1_coverage_k.py | calibration | appendix |
| tables/T1_conditions.tex | tab1_conditions.py | conditions | first grid (rows: i.i.d., org.-held-out, later 40/60/80 %, top 20 %) |
| tables/T2_history.tex | tab2_history.py | curves, cond_curves, cond_h4, cond_kstar, kstar | history/score conditions; both sources, rows kept 50/25 %, entries kept 50/25 %, MNAR low scores (MTEB and OLLB-v1; partition conditions are not in T2); rows appear when `cond_*.csv` has them (rerun make_all); main-row k* is marked `†` because the second-grid k grid is coarser. Loss `D` (greedy A-opt., vs main run) with CI, bold where loss exceeds the main-run gain of design (CI of the difference > 0); main row carries the gain; about 5.0 in wide at `\scriptsize` |
| tables/T3_kstar.tex | tab3_kstar.py | kstar | factor predictor, two references x delta; selectors random, QR, greedy log-det, greedy A-opt. (no k* rows for wrapper, stratified, max-variance); `n.r.` = reference not reached |
| tables/T4_design_vs_predictor.tex | tab4_design_vs_predictor.py | symmetry | appendix (Table 1 there; the main text states the result and points to it); MTEB and OLLB-v1 x k in {2,4,8,16}, org.-held-out; gain of the best of six alternative selectors and of five alternative predictors over (factor, random), D\* = difference, each with CI; the alternative best at the point estimate is named with its share of replicates; `larger` by the interval of D\* (above 0 predictor, below 0 design, else not separable); 5.4 in wide at `\scriptsize` |
| tables/T5a_fixed_predictor.tex | tab5_fixed_codesign.py | symmetry, ridge_fallback | appendix; D\*[p] with the default predictor fixed at ridge, kNN, soft-impute, factor: grid k where design / neither / predictor is larger (runs of grid values) and D\*[p] at k=4, 16; `†` = MTEB ridge at k=100 is the zero fallback; 5.1 in wide |
| tables/T5b_codesign.tex | tab5_fixed_codesign.py | codesign | appendix; co-design: d = E(p, greedy A) - E(p, co-designed) per scoring predictor and D_cd, k in {2,4,8,16}, point estimate over its interval, bold where the interval excludes 0; 4.7 in wide, 2.4 in high |
