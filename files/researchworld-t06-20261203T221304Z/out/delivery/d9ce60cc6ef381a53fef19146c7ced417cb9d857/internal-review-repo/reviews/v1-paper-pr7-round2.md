# Review of version 1, round 2 (paper-repo#7, head d378951)

Document read: `document` branch, `main/document.pdf`, built-from d378951d586d (= PR head), 21 pages, main text 9 pages, no unresolved references.

## Round 1 findings
- M1 (abstract/introduction unreadable on a first read): resolved. The abstract now states problem, gap, definition of the budget, the three statements and their results in plain terms; kappa/N_eff are no longer used before they are defined.
- M2 (label-source interval ignored dependence among claims): resolved. experiment-repo#10 delivered a question-level bootstrap (170 replicates, `qboot_*` columns, `results/controls/qboot_summary.csv`). I checked the paper's 0.26-0.47 and 0.29-0.43 (factors 1.30-1.60 and 1.34-1.54; abstract/intro 30-60% and 34-54%) against `qboot_fixed_*` (0.256-0.471, 0.286-0.425). The text also says the median 0.27 is over claims whose differences range 0.11-0.78. Arena/MT-Bench matched-set contrasts keep the claim-level interval and are said to.
- m3-m6: 384 is now consistent; Fig. 3d axis label is spelled out and legible; Fig. 3 caption covers four panels.

## Remaining (may, not blocking)
- m7: `code/REPRODUCE.md` (experiment-repo f505a19) maps "Fig. 4b pooled flip, appendix" and "Fig. 5 controls"; the delivered PDF has Fig. 4 removal (main), Fig. 5 pooled flips (appendix), Fig. 6 controls (appendix); paper text itself says "Figure 6 in Appendix F". Please align, and make sure the copy of REPRODUCE.md in paper-repo is the updated one.
- m8: the conclusion says the budget is set "within a factor 1.5 to 1.8 between designs"; Section 5.2 and the limitations say this is not identified with one dataset per design. A clause such as "across the four designs studied" would remove the tension.
- qboot is 170 replicates (jobs stopped); the paper's endpoints are quoted to two decimals, which is about the uncertainty. Disclosed in results/README.md, could be a footnote.

## Conclusion
Approve version 1 (no must finding left).
