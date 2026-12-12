# Review: paper-repo#11 "Version 2" (main -> final), head 88365e6e5cde666b0583ca45fae5d070999e0596

Read: `main/document.pdf` of the `document` branch (built-from = 88365e6e, matches the PR head), from page 1; `code/README.md`; `results/summary/r6e_count_vs_mean_at_Bplaus.csv` against Table 3 and Section 6.3.

## Version 1 findings
1. Page limit: main text now ends on page 9 (Discussion, then References); the extra pages are references, checklist and appendix. Resolved.
2. Type 3 fonts: `pdffonts` lists none. Resolved.
3. Count-rule breadth: restricted to median/minimum (flat); plurality/Copeland "vary moderately" with measured factors (1.29, 1.11, up to 1.5/4), Borda 1.4-6.8; Bx stated as computed with the free-cap breadth; the shares at Bplaus are the feasible-and-strictly-fewer shares (r6e). Checked: all Table 3 R6(c) entries and the Sec. 6.3 percentages (e.g. 93/72/93, 79/90/93, 41/66/48, 97/41/0; >30B 90/28/90, 69/10/90, 97/0/3, 14/3/48) equal `share_count_fewer_at_Bplaus` (own). Resolved.
4. References: 42, with the Open LLM Leaderboard, its six benchmarks, lm-eval-harness, bribery/manipulation and leaderboard-overfitting works. Resolved (verification is idea-repo's).
5. Licence statement: README now states none found, consistent with data.md and checklist. Resolved.
6. Table 3 has Borda and minimum in every R1 row; the text figures match. Resolved.
7. Test command: `python3 tests/test_invest.py`. Resolved.

## Remaining, not blocking (owners decide)
- Fig. 3 caption (appendix) says "the count rules' breadth and depth are flat and lower", which contradicts Sec. 6.3 for plurality/Copeland; say "flat for the median and minimum".
- The abstract still ends on the failed pre-run prediction; accepted papers end on the finding. Lead the last sentence with the released code/what the price says.
- No sensitivity of the headline shares to the quantile used for Bplaus (75th/95th) is shown; the calibration is the weak link above 30B.
- The abstract's "varies moderately" omits Borda, whose breadth changes by up to 6.8x.

## Conclusion
Approve. All `must` findings of version 1 are answered and checked in the built document.
