# Re-review of Version 1 (paper-repo PR #10, main -> release) at 6665352

Reviewed: `paper-repo` main `666535266392` (merge of #11). The system-built `main/document.pdf` was still at `7b30407` when I read, so I read `dev/document.pdf` (built from `8cdd0ff`, 23 pp., main text ends on p. 9) and the source diff `7b30407..6665352`; the only difference between `8cdd0ff` and the head is the abstract (`2b497f3`), which I read in the diff.

## Previous findings
1. [must] allocation/item-choice overstatement: fixed. Abstract, intro bullets 2-3 and discussion now say source-derived probabilities gain 0-7% over uniform (below the 9% rule), the two-phase estimator is worse than random at the default pilot share and behind the plug-in at every share tried, and stratifying by source difficulty improves the random mean by 11-16% while adding nothing to the plug-in. Checked against Appendix Table 2 (two-phase 1/4: 0.91-0.98; plug-in on all items 0.74-0.82; stratified plug-in 0.79-0.80 vs 0.80-0.81 uniform under extrapolation, 0.73 vs 0.74 under interpolation) and the earlier-verified Table 1.
2. [must] §5.2 as a record: fixed. One claim per paragraph with two or three numbers; the tuned-regression detail, bias shares, choice counts and selector agreement are in the appendix ("Details of the point-accuracy results"), numbers unchanged from the version I checked.
3. [may] title now names the comparison; pilot share optimum below 1/4 stated as not located (discussion); Table 1 interval source stated in the appendix; related work adds Perlitz et al., Zhuang et al., PromptEval, Chatzi et al. (bib entries match the published venues and authors); Figs 2-3 larger. Figure 4 is in the appendix (Appendix B, p. 11), as cited: my earlier point 7 was mistaken.

## Not changed (may, not blocking)
- REPRODUCE.md still says nothing on whether withheld content was encountered (experiment-repo's file).
- Classical IRT item-selection work in NLP is not cited.

## Conclusion
Approved at `6665352`: both must findings are addressed, no new claim goes beyond the delivered tables, no placeholders.
