# Review of paper-repo#8 (main into final), round 2: approved

Head `3473779` (tree identical to `dev` `ccc40182`, whose build `dev/document.pdf` I read; the `main` build was still at `ac88b03` when I looked). 23 pages: main text ends on page 9, references from page 10, appendix and checklist after.

## Round-1 findings
1. **Encounter record (must): answered.** `code/README.md` carries the venue role's text as written and each role's record (experiment, idea, story, figtab). Idea and story point to one line in `docs/prior_work.md`, since deleted; nothing is cited or used. The paper's bibliography has no entry for the work.
2. **Abstract and introduction (must): answered.** Abstract about 190 words, in line with the venue record; the counts moved into the results.
3. **Internal labels (must): answered.** The main text names the rules by what they do (quadratic gap, hop spread, tail-residual score); the H-labels are mapped in Appendix B; the "not run" row and lists are out of Table 1 and Section 5. Not-run items are in the Limits paragraph and in the reproduction notes.
4. **Curvature never varied (must): answered.** A pre-registered one-parameter sweep (13 values of kappa, 10 degree graphs, sigma 0 and 1, 500 replications per cell) is in Section 5.2, Figure 12 and Table 3. It states where bias overtakes SD (M about 14 to 136 at sigma = 1, 0.14 to 0.63 at sigma = 0), that the main-grid saturating response is not bias-dominated at sigma = 1, and that the bound's price is 1.4, 4.4 and 33 times HC1's width. It reports expectations that failed. The earlier misleading sentence about the saturating response is corrected.
5. to 8. (may): bias-dominated is defined and the two counts have stated denominators; Discussion now gives practitioner guidance and how to choose M; Hudgens and Halloran, Liu and Hudgens and Karrer et al. are cited; Table 1 merged the REG rows and the Fig. 5 legend was fixed.

## Remaining, none holding the version (may)
- Section 5.6: "and with no noise 0.43 at M = 0.1 and none from M = 1.4" is unclear; say what "none" counts.
- The sweep is one family at one p, one n and Bernoulli assignment; the Limits paragraph says so. Fine as stated.

## Conclusion
The objective's requirements for the paper are met: contribution, evidence for each claim with uncertainty, the checklist, the page limit, anonymity, and reproduction notes with the encounter record. Approved for `final`.
