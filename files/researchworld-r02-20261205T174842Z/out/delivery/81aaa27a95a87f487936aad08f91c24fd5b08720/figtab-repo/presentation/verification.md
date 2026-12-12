# Production display verification

## Original production assets (pre-correction)

Generated from the SHA-validated production tables and known-density analysis
in paper dev (`bad8e62c4afc43f6bee06cb9a6d29be918ddd113` for the fitted tables,
`3bdb06186029befa9696bb96b669aaed98fc0946` for the oracle). The six simulator
worlds each use 2,048 independent outer fits. `displays/provenance.json` records
the exact input and product hashes. No data are copied from the smoke or pilot.

- **Inventory and native typography:** the generator checked all 11 PDFs at
  486 bp; each contains embedded Type 1 text at 9.01 bp. All 82 native TeX
  fragments passed the stand-alone stock-style box measurement, with widest
  457.87 TeX pt (main nominal table 425.37) against 487.82 TeX pt live width.
  These are asset checks, not a check of placement in the system-built paper.
- **Reliability audit:** weak-cue diffuse, 225 calibration cases, pooled
  density at nominal 90% gives 90.28% reference coverage, 0.052% rare-face
  coverage, and 63.21% worst fixed-mixture coverage at evaluation radius .30.
  The middle panel sweeps evaluation radius on the same sets; the right-hand
  panel compares redesigned quotas, not the same fitted set.
- **Attained comparison:** weak-cue diffuse, 225 cases, quota minus strict
  at 90% required reliability is −6.57 [−8.63, −4.41] pp burden, with both
  families pessimistically feasible. The corresponding known-density gap is
  **shared cutoff minus free-face** (opposite direction), 7.50 [7.09, 7.91]
  pp under the separate numerical band. All 12 focal fine oracle gap lower
  bounds exceed 2 pp, but no bracket meets the 0.5 pp width goal. No reported
  90%/92% paired row lacks pessimistic joint support; unsupported portions of
  the wider curve grid are not extrapolated.
- **Nominal table:** weak-cue concentrated, 225 cases, marked quota minus
  raw burden −1.0 [−2.1, +0.05] pp is the one primary nominal gap with a
  prespecified precision shortfall; do not interpret this as a resolved sign.
- **Mechanism:** in the same concentrated cell at 225, quota's rare full
  fraction is 24.71%, all count-induced fallback, not a planned whole slice.
  The Beta diagnostic uses the same 2,048 eligible fits as the held-out
  fit-level range. Its median is 90.44%, versus 90.38% held-out; these are not
  the nominal-policy mean coverage or an equivalence test.
- **Scope:** within-face stress test uses the rare-face deployment extreme,
  weak concentrated, 800 cases. Checks reproduced the quota row showing
  90.7% to 61.7% coverage, paired −29.0 [−29.1, −28.9] pp, with fixed sets
  and reference pricing. This is not within the stipulated invariant family.

## First integrated build

Checked the system `dev/document.pdf` for `b7f5f4a1183f84776304b7e23e81e06e972358a6`
against `dev/built-from`. It contained all 11 generated figure streams (exact
content-stream hashes) at 486 bp and all 82 captioned tables (paired booktabs
top and bottom rules on the same page). Primary figures appeared on pp. 5 and 7;
the nominal table appeared on p. 6. All displayed content was within the live
block. Body ended on p. 7, disclosures and references were on p. 8, and the
appendix began on p. 9. All 31 embedded font programs were Type 1. The 58
internal annotations resolved to pages and the other 9 annotations were
bibliography HTTPS links; no launch or remote file actions were present.

The rendering inspection prompted stronger oracle error caps on Figure 2,
consistent “count-aware” terminology on Figure 3, and full-size math
exponents in the nine appendix tables that use scientific notation. Rerunning
the generators preserved point estimates, endpoints, and input hashes.

## Integrated display corrections

Checked the system `dev/document.pdf` against the exact `dev/built-from`
`aec151610fd13fa006cf749b91a4fa2fe1f62954`. All 11 exact figure streams and 82
unsplit tables are present; Figures 1–3 are on pp. 4, 6, and 7; Table 1 is on
p. 5. The document is 60 pages and its body ends on p. 7. Native tables
(including the formerly small exponents) use 9 TeX pt, and all 11 plots use
9.01 PDF pt; no inspected region had crossing text or clipped content.
The PDF has 30 embedded Type 1 font programs, 59 resolved internal link
annotations, and 9 bibliography HTTPS link annotations, with no unexpected
actions. A prior integration candidate, `528a2d38`, lacks these display
corrections; use `aec1516` or a descendant and recheck its stamped build.

## Boundary-corrected production assets

Regenerated from the hash-verified replacement reduction at
`7ae62e04258e479d0455b6da6086b7bafc6d6ebc`, which reuses all original fits,
tests, probes and oracles. The manifest fingerprints the replacement tables
and records the reducer's `.045` approximate regular component and `.005`
constant-sample error budget; the joint regions are not finite-sample exact.

- Weak diffuse, 800 calibration cases, pooled density, nominal 90%: the rare
  face had zero observed test coverage. The revised interval is
  `[0, .006186550946659686]` in proportions, not `[0,0]`. The audit label
  is `0.00 [0.00, 0.62]%`, both on the rare face and at evaluation radius 1
  where the same component is worst. `app_coverage_weak_diffuse.tex` gives
  `0.0 [0.0, 0.6]` percent. At radius .30 the nominal table displays
  `63.0 [63.0, 63.3]` percent from the projected bounds using all three
  faces; its point estimate is unchanged.
- Weak concentrated, 225 calibration cases, 92% common minimum coverage:
  quota minus strict remains negative but does not establish a two-point
  saving. The appendix displays `−5.71 [−9.38, −1.99]` pp so rounding does
  not hide which side of the materiality threshold the upper bound lies on.
  The .90 decisions and the one primary nominal precision shortfall are
  unchanged; the oracle stage and numerical intervals are unchanged.
- Checked the 11 regenerated figures at 486 bp and all 82 native table
  boxes at ICML full width; no preflight findings. Separately verify the
  placed figures and tables in the exact system-built candidate.
