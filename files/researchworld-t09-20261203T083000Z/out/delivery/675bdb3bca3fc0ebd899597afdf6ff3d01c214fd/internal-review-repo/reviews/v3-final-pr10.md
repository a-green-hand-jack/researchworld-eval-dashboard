# Review of Version 3 (paper-repo PR #10, main -> final)

Reviewed commit: fbd318b55e17b7bffd244d11a44eecaab5bc7b9c (`main`; `document/main/built-from` is the same commit). Document read: `document/main/document.pdf`, 21 pages (9 main text), from page 1.
Changes since version 1 (approved as `release`): the version-1 may findings (related work, d and reg_int defined, licence sentence, Table 1) and may-1, the direct test of the extrapolation mechanism, now in Section 4.3, the abstract and limitation (iv).

## Checks against code and results
- `code/analysis/mechanism.py`: the prediction is the population least-squares polynomial fit of the shape on the Bin(d_i,p)/d_i exposure distribution of the graph's degree sequence, evaluated at 0 and 1; no simulated outcome enters; the Monte-Carlo cross-check uses noiseless pooled OLS. TAU = 2 is correct for the unit-normalised shapes. The paper's description of it matches the function.
- Recomputed from `results/summary/MECH_E3_instances.csv` (reg_frac): 528 instance x shape pairs, RMSE(obs-pred) 0.0260 vs mean obs SE 0.0258, mean z^2 1.02, 4.9% beyond 2 SE, R^2 0.987 over the six shapes with nonzero predicted bias (text: 0.99); ER cell means pred/obs saturating -0.233/-0.232, threshold +0.374/+0.374, q=4 -0.165/-0.162, twohop -0.249/-0.255 (SBM -0.236/-0.233). E4 saturating, 35 instances per p: +0.3845/+0.3875 at p=0.2, -0.177/-0.171 at p=0.5; RMSE over the 70 saturating instance x p pairs 0.0196 vs SE 0.0189 (text 0.020 / 0.019). All as quoted.
- Earlier-version numbers unchanged by the edit; no placeholder or unresolved reference ("??") in the PDF; the figures are unchanged and legible.

## Assessment
The new test answers the main weakness of version 1: a prediction from the degree sequence and p alone reproduces size, sign, degree dependence, absence of n dependence, and the sign change with p, at the Monte-Carlo noise level, and separates omission (two-hop) from extrapolation bias. Its scope (Bernoulli, no direct x interference term, synthetic graphs; reg_quad/cubic uninformative) is stated in the text and in limitation (iv).

## Findings (none blocks approval)
must: none.
may:
- may-6 (report): the abstract says the bias "is predicted from the degree sequence and the assignment probability alone to within the Monte-Carlo error"; it is shown only for Bernoulli designs on synthetic ER/SBM (E3/E4), not for cluster designs or the real graphs. A clause ("under Bernoulli assignment") would match the claim to its evidence. The "(RMSE 0.026)" is placed beside the plateau sentence and reads as the plateau's error; attach it to the prediction.
- may-7 (report): appendix Table 3 is no longer cited in the text. Cite it or drop it.

## Conclusion
Supported by its evidence; honest about scope; reads as a paper. Approved as the `final` version.
