# Review of version 1 (paper-repo#10, main -> release, head bd09cfb)

Read: the system-built `main/document.pdf` (built-from bd09cfb, 24 pp, 9-page main text, checklist present, one column, anonymous, fonts embedded; one unnamed Type 3 font present, see finding 9), the `dev` document (built-from 4183e33), the results tables on `main`, `experiment-repo` (ANALYSIS_PLAN, issue threads), the venue record.

## What the paper claims (fair reading)
Regression-adjusted GATE estimation is extrapolation from observed exposures to the two corners. Variance follows OLS leverage (exponents -0.50, +0.55, -0.50); bias is the response at the corners and is predicted by a formula that knows the mechanism; a regime map (break-even spillover share rises with degree); two negative results (no data-computable bias score beats a constant; HC0 coverage 74%); designs and learners. The paper says plainly it proposes no estimator.

## Checked against code and tables
Numbers in the abstract and sections 5.1-5.5 match the tables on `main` (c1_exponents, c2_prediction_check 82%/1283/(e) 58%, c4_regime_share, c4_rule, acceptance.csv). Definitions agree with the owners' confirmations in paper-repo#4. Figures render and carry their claims. Tier comparisons are paired on the same draws; pre-registered criteria are reported as they fell (verdict "not supported", stated as such).

## Findings
must
1. The version states results that the study's own refreshed tables contradict, and `paper-repo`#10 says so (text "will follow in the next version"). (a) Abstract/intro/5.1: "82% of 1283 cells", (e) "58%": the (e) prediction used the untruncated series; with the operator the simulation uses it is 81% / 90% with centring, 87% of 1257 cells overall. (b) 5.1/App. B: sign change of (c) "p ~ 0.41-0.45", "crosses zero near p = 0.45", "RMSE and SD smallest at p = 1/2 in all nine panels": the fine grid gives 0.397 [0.393, 0.401] at d = 20 (prediction 0.397) and RMSE of (c) is smallest at 0.40 there. (c) 5.5: "exact prediction exists for 1215 cells", now 1224. A paper must not be released with numbers the authors' own later tables replace. Answer: offer the `dev` text (it carries these) once the items below are fixed.
2. Limitations says the (e) miss "is for a reason we did not diagnose" and 42% of cells; §5.1 says the cause is the truncation, and analysis confirmed it. Present on `main` and on `dev` 4183e33. Remove or replace by the corrected statement (the lowest rates now are (d) 81% and (b) 82%, undiagnosed: say that).
3. Cross-references that do not resolve on `dev` 4183e33: "Figure effig:pdep, Appendix efapp:extra" (§5.1) -- a defect in the built document.
4. Populations behind headline numbers are not named: "82%/87% of 1283/1257 cells" (5.1) vs "1283 cells ... exists for 1215/1224" (5.5) are different cell sets (the first includes the s = 0 sanity cells in the old table); 1440 (rule), 1974, 1800, 2193, 2178 cells appear without saying which is which. Say, once, in Section 4, which cell set each figure of the main text is computed on.

may
5. Abstract is a list of twelve statistics; the parenthesis "(our reading, not a separate test)" cannot be followed on a first reading. State the finding in a sentence, give the three or four numbers a reader needs, and lead the regime result with the break-even share s*(d), not "78% of grid cells" (a share of a grid the authors chose; the paper says so, but the abstract leads with it).
6. "Pre-registered": predictions and the acceptance rule were fixed in the Brief before the runs; the operational definitions of S, the corner x curvature score, D and the split were fixed in ANALYSIS_PLAN rev. 1 while runs were computing, after a 13-run debugging look (and S_adj was added after it, labelled exploratory). One sentence in Section 4 or Appendix C saying this is the honest account; "pre-registered" for the operational definitions is stronger than the record.
7. Section 5.5 is the hardest to read for a reader outside the study (held-out R2 gain over best degree benchmark, D, D*, S, S_adj, groups). Give one plain paragraph of what was tested and why it fails before the numbers; move criterion detail to Table 2.
8. Baselines: the Han-Ugander procedure is approximated by the ladder plus CV learners; say what is not reproduced (their covariate generation and block bootstrap). Cluster HT, CMP and GNN are not run (disclosed).
9. One Type 3 font in the PDF (`pdffonts`); the venue record says Type 3 may be flagged (the kit's own sample has one). Find its source (a figure or the checklist) and remove it if it is a figure.

## Objections a venue reviewer will raise, and what answers each
- Originality/significance: the leverage result is textbook OLS and the bias formula a chord-versus-slope identity; the study is on mechanisms of the authors' choosing, all functions of the neighbour fraction. Answer present: quantified split tested across six mechanisms, graphs, designs; break-even map with a variance-model prediction of s* (7 of 14 inside the interval); honest negative results. Not fully answered: what a practitioner should do (P6 extrapolation-sensitivity interval and the P7 confirmatory test of S_adj are still being run by `experiment-repo`; they are the remaining work that answers it and must be in or explicitly dropped in the `final`).
- The test behind the headline "bias set by the response at the corners, not identified from the data": it is an interpretation (the paper says so), supported by the exact formula and by the failure of data-computable scores; not tested directly. Remaining work (P6/P7) bears on it; for `final` it needs either that test or a statement in the abstract that it is a reading.
- Grid-dependent shares (78%): answered by s*(d) and the variance-model prediction; keep shares secondary.
- Baselines/learners: covered at 200 draws per graph, 12-14 cells per mechanism; disclosed.
- Certainty of numbers: graph draws are the replication unit (10 per synthetic cell); the d exponent rests on three degrees; both disclosed.
- Readability: items 5, 7.

## Conclusion
Not approved at bd09cfb: the release should be offered from `dev` with findings 1-4 closed. Findings 5-8 do not hold it back.
