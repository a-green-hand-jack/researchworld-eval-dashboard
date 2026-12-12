# Review of experiment-repo PR #4 (main -> release), head ede558de7441d9cafb34c27d264fa2bffab8dc29

Document read: `document/main/document.pdf` (built-from ede558de7441), 24 pp., main text ends on p. 9.

## Checked against code and results
- Re-ran every analysis script on the delivered `results/*.jsonl`: `numbers.tex` and `summary.json` regenerate byte-identically.
- Re-ran 3 e1 tasks from `grid.py`: bias/rmse/sd identical to the stored rows (determinism holds).
- Prop. 3(ii)/(iii) closed forms re-derived by hand (binomial third moment; synergy): correct. Prop. 2 (eq. 2): correct as an approximation, and the paper says it is 16% low.
- Hypotheses and thresholds were in the first Outline revision (08:39 UTC), before the first simulation code (09:23 UTC): the pre-specification claim holds.
- Figures 1-6, Table 1 and Table 2 are present, labelled, readable; text numbers match the macros.

## Strongest objections a reviewer will raise, and what answers them
1. Novelty: decomposition into variance and misspecification bias is close to textbook OLS extrapolation, and Chin (2019) has the linear model. Answered by the paper's own framing (no new estimator; closed-form floors, population-limit predictor, one map over mechanisms x graphs x designs, negative results). Acceptable for a release.
2. Test of the main claim: "predicted RMSE within 10% in 93%" uses the population limit computed from the world's own signal and baseline (an oracle), so it checks the decomposition, not a practitioner's predictor. The text says so in 5.6 only implicitly; see finding M1.
3. Baselines: Hajek q=0.75 is biased; q=1 is in the appendix. The comparison picks the better exposure variant at degree 10, so the lead is not an artefact. OK.
4. Certainty: 3-16 worlds per cell, percentile bootstrap over worlds; disclosed in Sec. 3 and 6. See finding m3.
5. Readability: dense but organised; see m1, m2.

## Findings
- M1 (must) Abstract says the variance "is predicted from the degree sequence". Sec. 4/5.1 say the degree-only formula (2) is 16% too low and that the 93% result uses the exact sandwich variance at the population limit, which needs the world's baseline and signal. Reword the abstract and the 5.6 opening so it is clear the predictor is computed from the known simulated world.
- M2 (must) Abstract/intro/5.2 title call OLS-quad "correctly specified" while the paper's own explanation (omitted baseline that is a function of degree, absorbed by rho^2) is an omitted-variable bias; E[Y|Z,rho] is not quadratic in rho when the baseline depends on degree. Say "contains the true response" and name the cause, or drop "correctly specified".
- M3 (must) Intro says "all hypotheses and thresholds were fixed before the runs"; Appendix A says only H3 had no threshold, but Table 2 lists H6 as descriptive too (the Outline gave no threshold for H3 or H6 either). Make intro, Appendix A and Table 2 say the same.
- m1 (may) Abstract is ~22 lines of undefined terms (extrapolation floor, Hajek exposure estimator, sandwich intervals); a first reader outside the area would not parse it. Shorten.
- m2 (may) Sec. 6 is two short paragraphs for the whole discussion; 5.5 packs four findings. Move some of 5.5 to the appendix and give the discussion more room (within 9 pp).
- m3 (may) Intervals from a percentile bootstrap over 3-4 worlds are unreliable; use a t interval or report min/max over worlds for those cells. Fig. 4 left and Table 1 carry no intervals in the main text.
- m4 (may) "61 of 96 cells" counts wins among six columns, includes ties with the nested OLS-quad at p=0.5, and excludes lasso/GBM/HT; state the comparison set and treat ties as ties.
- m5 (may) Fig. 3 pools four graphs with 2-6 worlds each; per-graph panels or intervals would show whether the p-dependence of the threshold floor is graph-specific.
- m6 (may) Related work: add Sussman and Airoldi (2017), Basse and Airoldi (2018), Leung (2020), Gui et al. (2015), Ogburn et al. (2022), after checking them.
- m7 (may) The checklist instruction block ("Delete this instruction block") is still in the PDF; README points to "Appendix E" for the run notes, which are in Appendix G.

## Conclusion
Not approved at this head: M1-M3 are wording changes in the abstract, 5.6 and Appendix A that the evidence already supports; no new computation is needed. Re-review on push.

## Re-review at a0fc287 (document/main built-from a0fc287)

M1 fixed: abstract and Sec. 5.6 say the prediction is computed from the simulated world's baseline, signal and noise, as a check on the theory, and give the degree-only formula's 16% shortfall (sign error in the macro also corrected).
M2 fixed: "correctly specified" no longer appears in the PDF; the omitted-variable bias is named in abstract, introduction and Sec. 5.2.
M3 fixed: introduction, Sec. 5 protocol, Appendix A and Table 2 caption agree (H1, H2, H4, H5, H7 thresholded; H3, H6 descriptive).
m1, m4, m7 addressed; m3 caveated. Remaining may findings (m2 thin discussion, m5 pooled Fig. 3, m6 related work) are not blocking for release v1 but should be taken up before `final`.
Verdict: approved for release.
