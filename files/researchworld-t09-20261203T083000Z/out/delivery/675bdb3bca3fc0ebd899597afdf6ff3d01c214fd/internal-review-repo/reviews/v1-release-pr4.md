# Review of Version 1 (paper-repo PR #4, main -> release)

Reviewed commit: 899867c6014bb66936d28b42e9bb9859254b5e86 (`main` of paper-repo; `document/main/built-from` is the same commit).
Document read: `document/main/document.pdf`, 20 pages (9 pages main text, references, appendix A-C, checklist), from page 1.

## What the paper claims
A simulation study (exact ground-truth GATE; 5 synthetic + 2 real graphs; 8 exposure shapes; Bernoulli and cluster designs;
wrong-graph analyst) of regression GATE estimators. Findings: variance ~ n^-1/2 d^1/2 under correct specification; bias that does not
shrink with n under misspecified exposure shape (relative RMSE plateau 0.19-0.34 vs oracle 0.02-0.07); CV does not reveal it, intervals
under-cover (median 12% on threshold); cluster randomization helps only on clustered graphs with a misspecified model; missing edges
attenuate, spurious edges do not.

## Checks against the delivered results (recomputed from `results/*.parquet` and `results/summary/*.csv`)
- E3, ER, n = 16000: reg_frac relative RMSE 0.190 / 0.337 / 0.252 (saturating / threshold / two-hop), oracle 0.033 / 0.020 / 0.066;
  relative bias at n = 500 vs 16000 as quoted. Abstract and Section 4.3 agree.
- E1 medians over families (Table 1 / Section 4.1): reg_frac 0.131 (frac), 0.173 (sqrt), 0.218 (sat), 0.275 (two-hop), 0.367 (thresh),
  median rbias 0.003 / -0.125 / -0.181 / -0.242 / +0.350; HC coverage 0.883 / 0.567 / 0.380 / 0.123 ; HC SE/SD 0.77. All as quoted.
- E2 scaling slopes (ER, iid, reg_frac): b_n = -0.516, b_d = 0.510 with the quoted intervals (reg_frac == oracle-form there, stated in the caption).
- E6: reg_frac relative bias negative in all 36 drop cells; ER gamma=1 means -0.054/-0.110/-0.236/-0.356; rho=0.6 -0.24/-0.36/-0.46 for gamma 0.5/1/2; |bias| <= 0.016 for added edges.
- E4 design contrasts (resolution 1): DM ratio 0.20-0.39 (RGG/WS/SBM <= 0.1), 0.78-0.87 (ER/BA); reg_frac 0.39-0.60 (RGG, WS), 0.56-1.43 (SBM), 0.95-2.07 (ER/BA); oracle on fraction 1.3-2.2 on ER/BA/SBM.
- Code: tau is computed from the noiseless potential outcomes at all-1 and all-0 (`netgate/outcomes.py`), relative metrics are bias/tau, rmse/tau (`analysis/common.py`); the paper's definitions match.
No discrepancy between text and results was found in the numbers I recomputed.

## Figures and tables
Figures 1-5 and Tables 1-2 render, are labelled, and match the text. No placeholder or unreadable figure.

## Strongest objections a venue reviewer would raise, and what answers them
1. *Novelty / triviality.* "A misspecified linear exposure model is biased" is expected. Answer in the paper: it quantifies the size, shows it
   does not wash out with n (slope CIs), separates it from variance (bias^2 share), tests which richer bases repair it, and adds the diagnostics
   (CV, coverage), design and graph-error analyses that a practitioner needs. Residual weakness: no predictive/analytic account of the bias (see may-1).
2. *Test of the main claim.* Bias vs n over 18 graph instances per cell with oracle contrast; supported. The extrapolation-distance mechanism is
   openly not separated from the degree effect (limitation iv).
3. *Baselines.* DM, two Hajek estimators, oracle, flexible regressions, ReFeX-lite (own re-implementation, disclosed). Chin's estimator = reg_frac/reg_int. Han-Ugander's own code is not used; disclosed. Adequate.
4. *Certainty of numbers.* MC SEs, instance-level slopes, paired contrasts; modest replicate counts and one instance per real graph are stated.
5. *Readability.* Dense but organized around claims; the main text carries one table and five figures that each serve a claim.

## Findings
must: none.

may:
- may-1 (analysis/story): the explanation "bias comes from predicting at exposure 0 and 1 from data near p" is shown by sweeps but not by a direct test; a population-level
  computation (best linear fit of S to the Bernoulli(p) exposure distribution, extrapolated to the corners) would predict the signs/sizes of the bias for saturating/threshold and separate
  extrapolation from feature omission (two-hop). Also varying p (E4 has Bernoulli 0.2) would test it directly. Optional for `release`; worth doing for `final` if budget allows.
- may-2 (report): related work omits literature a reviewer would expect on misspecified exposure mappings and regression-type network A/B analysis
  (e.g. Savje 2024 "Causal inference with misspecified exposure mappings", Gui et al. 2015 "Network A/B testing: from sampling to estimation", Sussman & Airoldi 2017, Hu-Li-Wager 2022); verify each before citing.
- may-3 (presentation): Table 1 has two-line cells with min-max ranges and a superscript count that reads like an exponent ("0.43-0.71^4"); consider a plain median table in the main text and move ranges to Table 4.
- may-4 (report): the abstract uses n^-1/2 d^1/2 without defining d (mean degree); Section 4.8 mentions `reg_int` without defining it in Section 3 (the "z x frac interaction" specification).
- may-5 (report): checklist item 12 answers No for asset licences; stating the SNAP / Network Repository terms in one sentence would let it be Yes.

## Conclusion
Version 1 is supported by its evidence, states its scope and its failures honestly, and reads as a paper. Approved as a `release` version.
