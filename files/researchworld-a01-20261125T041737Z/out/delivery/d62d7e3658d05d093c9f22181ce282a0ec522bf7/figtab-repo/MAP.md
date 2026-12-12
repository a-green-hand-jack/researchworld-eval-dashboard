# Map: item -> script -> input files

Run from the repository root: `PYTHONPATH=. python3 -m figtab.<module> --results <DIR> --out <DIR>`
(`<DIR>` = the result files of `experiment-repo`, see CONTRACT.md; every input has a `.meta.json`).
Each figure writes `<stem>.pdf` and `<stem>.inputs.json` (the meta files it read and its options).

| item | claim carried (Outline rev 4, §4) | module | inputs |
|---|---|---|---|
| Fig. 1 `fig1_frontier` | (a) the price spans orders of magnitude across rules, and the order differs by leaderboard; (b) it depends on breadth k for a typical HELM target (C2) | `figtab.fig_frontier` | `summary.csv`, `frontier.csv` |
| Fig. 2 `fig2_points_vs_ranks` (5.5 x 2.3 in) | (a, b) R = CFP_Borda/CFP_mean is not constant and is below 1 for most targets ((a) points, (b) z-units); (c) CFP_Borda is the relaxation rho_t up to the shown gap (post hoc), all targets of rank >= 2 (C3) | `figtab.fig_ratio` | `ratio.csv` |
| Fig. 3 `fig3_feasibility` | cheap in points is not plausible: uplift percentile of the optimal plans, feasibility under q-caps, replay of observed uplifts (OLL) (C5, S1) | `figtab.fig_feasibility` | `uplift_pct_oll.csv`, `feasibility.csv`, `s1_replay.csv`, `summary.csv` (check) |
| Fig. 4 `fig4_dose_response` (`_z`) | price vs initial gap/rank and n (C4; first to cut) | `figtab.fig_dose` | `dose.csv` |
| Fig. A `figA_density` (appendix) | the prespecified density pi/g does not predict R beyond the null bands | `figtab.fig_density` | `ratio.csv`, `ratio_null.csv` |
| Fig. A2 `figA2_feasibility_bins` (appendix) | feasible fraction by target-rank bin, cap and rule, both leaderboards | `figtab.fig_feasibility_bins` | `feasibility.csv` |
| Fig. A3 `figA3_sstar` (appendix) | S1b: share of the 549 observed vectors that make the target first at some s <= 3, and the median s*, by rule incl. plurality and Copeland (OLL) | `figtab.fig_sstar` | `sstar_summary.csv` |
| Table 2 `tab2_leaderboards.tex` | leaderboards, fields, targets, caps | `figtab.tables --which 2` | `leaderboards.csv` |
| Table 3 `tab3_heuristics_<board>.tex` | heuristic excess over exact optimum | `figtab.tables --which 3` | `heuristics.csv` |
| Table 4 `tab4_summary.tex` | per-rule CFP (points, z, uplift percentile) and feasible fraction, with CI | `figtab.tables --which 4` | `summary.csv` |
| Table 1 (rules and solvers) | not delivered by figtab: paper-repo keeps it in `paper/sections/solvers.tex` (figtab-repo#3). `figtab.tables --which 1` still builds an unused static copy | none | none |

Venue (NeurIPS 2026, `venue/venue.md`): one column, text block 5.5 in, no figure type rule; we use >= 7 pt at placed width (venue-repo recommendation), embedded Type 42 fonts. Figures are 5.5 in wide with `\\includegraphics[width=\\linewidth]`. Figures are drawn at the placed width (constrained layout, no cropping), so printed size = drawn size.
All text in the delivered figures is 7.0 pt (checked with PyMuPDF on the PDFs; no mathtext subscripts).

`tests/run_tests.sh RESULTS_DIR` renders every item from the result files into a scratch directory, checks text size (>= 7 pt), font embedding and that a missing meta file is refused (`tests/check_pdf.py`).
Environment: Python 3.11, matplotlib, pandas (versions of the sandbox; recorded by `pip freeze` in the release).

Delivered copy: `paper-repo` `dev` at `figures/src`, `figures/CONTRACT.md`, `figures/MAP.md`, `figures/tests`; outputs go to `figures/*.pdf`, `tables/*.tex`.

## Delivered from real results

Inputs: `experiment-repo` `main` at c5cde45edfd25e24d474ee83414f2b72d94584c2 (`results/`; regenerate there with `python3 code/make_results.py`). Rendering commands (from the root of paper-repo, `RES` = that `results/` directory):
`for m in fig_frontier fig_ratio fig_feasibility fig_dose fig_density fig_feasibility_bins; do PYTHONPATH=figures/src python3 -m figtab.$m --results $RES --out figures; done; PYTHONPATH=figures/src python3 -m figtab.tables --results $RES --out tables`
(`--unit z` on fig_dose gives the z-unit version `fig4_dose_response_z.pdf`; `fig_frontier --rank N` another target rank for (b).)

Reading notes (what each item shows, from the files; captions are paper-repo's):
- Fig. 1a: median CFP (points, ceiling caps) over targets of rank <= 20 for the eleven rules both leaderboards share (mean, z-mean, power 0.5/2/3, Borda, Copeland, plurality, median, min, max; rev 7 added Copeland and plurality), circle HELM, square OLL, bar = the file's interval; beside it the feasible fraction under the plausible cap (OLL q=0.9, HELM 10 points per task; Wilson), dashed at 1. The k-th-largest rules L14, L43 (HELM) and L2, L3, L5 (OLL) are in `summary.csv` only.
- Fig. 1b: one HELM target, the rank-5 target (Claude 3 Opus (20240229)), cost under ceiling caps, points. A cross on the strip is a k for which no plan reaches first place (cost NA in `frontier.csv`). Bands (mean, Borda) are the file's lo-hi (score-noise bootstrap; an upper bound on measurement noise, not centred on the estimate). OLL frontiers (n = 6 tasks) are in the file, not drawn (flat from k = 2 or 3; no breadth claim). Other target ranks are in the file, not drawn.
- Fig. 2a, 2b: targets of mean-rank 2..20 (R is NA at rank 1), field "all", (a) points, (b) z-units; n = 19 per leaderboard. Thin line: `lo`-`hi` (score-noise bootstrap, not centred on R); thick line: `lo_field`-`hi_field` (80% family-cluster subsamples). Both clipped to 0.006..6. R = 0 is an open marker on the floor line (OLL rank 3).
- Fig. 2c: points only (`relaxed_lb` is NA in z), every target of rank >= 2 in `ratio.csv` (HELM 24, OLL 56; ranks up to 60 and 200, so more than panels (a, b)). rho_t is post hoc (note in `ratio.meta.json`). Log-log with y = x; Spearman correlation computed here from the plotted columns (HELM 0.9991, OLL 0.9999; written to `fig2_points_vs_ranks.inputs.json`); both columns grow with rank, so the correlation does not test the fit. HELM rank 4: rho = 0 with CFP_Borda = 0.43 (open circle on the left edge); OLL rank 3: both 0 (open square at the corner). The earlier panel of rho_t / CFP_Borda by rank was dropped for the page budget; its numbers are in the text.
- Fig. 3a: the uplift percentile (`uplift_pct_max`, points) of the cost-optimal plan of every target of rank 1..20 (one marker each), line = median, equal to `uplift_pct_median` of `summary.csv` (the script stops otherwise). Only the five rules of `uplift_pct_oll.csv` (no plurality, Copeland).
- Fig. 3b: OLL, targets of rank <= 20 pooled over the bins 1-5, 6-10, 11-20 of `feasibility.csv` (n = 20 per point), q on the abscissa, q = 1 is `best_observed`. Borda was solved only for q in {0.5, 0.9, 0.95} (`feasibility.meta.json`): its line skips 0.75 and has no point at q = 1. Wilson interval recomputed for the pooled counts (mean, Borda); targets share the field. Rev 7: plurality and Copeland are drawn here (they have every q of `feasibility.csv`, including 0.75 and 1); they are not in (a) or (c).
- Fig. 3c (the S1 replay item; panels are (a) uplift percentile, (b) feasibility vs q, (c) replay): OLL replay of the 549 observed uplift vectors at scales 0.5, 1, 2 for rank bands 2-10 (9 targets, solid) and 11-50 (40 targets, dotted); band = bootstrap over targets (`s1_replay.csv`). `s1_replay.csv` has the five rules mean, Borda, max, median, min only (no plurality, Copeland): their replay summary is the s* of Fig. A3.
- Fig. 4: gap and rank panels: one marker per target (cost 0 not drawn); n panel (HELM only): median over targets of rank <= 20 under random task subsets with the 2.5-97.5 percentile band.
- Fig. A: R vs pi/g, log-log, points and z, null bands: column permutation (filled) and factor model (dotted), 2.5-97.5 percentile per pi/g bin pooled over replicates and targets. The OLL permutation band is conditional on solved Borda ILPs (42 of 480 unsolved, excluded), slightly biased high in the upper bins, and rests on 12 replicates (`ratio_null.meta.json`).
- Fig. A2: the earlier Fig. 3: feasible fraction per rank bin for three caps per leaderboard (HELM uniform 2/5/10 points per task; OLL q = 0.5/0.9/0.95), six rules, Wilson bands for mean and Borda; `--field` selects a field variant (OLL).
- Fig. A3: `sstar_summary.csv`: s* = smallest multiple s <= 3 of an observed OLL base->fine-tune vector that makes the target (weakly) first; (a) share of vectors with a finite s* (f_lo-f_hi), (b) median s* over those vectors (s_lo-s_hi); both intervals: percentile bootstrap over targets of the band (`sstar_summary.meta.json`); rank bands 2-10 (9 targets) and 11-20 (10); observational, OLL only.
- Table 2: `Targets` counts include the rank-stratified targets up to rank 60 (HELM) or 50 (OLL); the summaries and CIs use ranks <= 20 (n_targets = 20 in `summary.csv`).
- Table 3: excess cost over the exact optimum, in percent, median over targets of rank <= 20 (bootstrap CI over targets); `(x% fail)` = share of targets where the heuristic did not reach first place (greedy step cap).
- Table 4: rules shown: mean, z-scored mean, power 0.5/2/3, median, min, max, Borda (the L_k rules of the file are omitted). CFP is the median over targets of rank <= 20 with the file's CI; `Feasible` is the share of targets for which first place is reachable under a plausible cap (OLL: plausible-uplift q = 0.9; HELM: uniform cap of 10 points per task; Wilson interval), while the CFP columns are under ceiling caps; `Uplift quantile` is the median percentile of the optimal plan in the observed OLL uplift distribution (OLL only).
- Not produced by experiment-repo, so not drawn: OLL-sub, Copeland, plurality, geometric mean, power mean p=-1, spillover, historical replay.
